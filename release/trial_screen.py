import argparse
import json
from contextlib import closing
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from storage import Problem, open_db, transaction


def valid_color(color):
    return color is None or isinstance(color, str) and bool(color)


def initialize_screen(db, grid, *, lab):
    if not isinstance(grid, list) or not grid or not all(map(valid_color, grid)):
        raise ValueError("起屏须为非空行序色号数组")
    with transaction(db, write=True):
        db.execute("CREATE TABLE IF NOT EXISTS screen (id INTEGER PRIMARY KEY, grid TEXT NOT NULL)")
        row = db.execute("INSERT OR IGNORE INTO screen VALUES (1, ?)", (json.dumps(grid),))
        if lab:
            db.execute("CREATE TABLE IF NOT EXISTS screen_observations (id INTEGER PRIMARY KEY, grid TEXT NOT NULL)")
            if row.rowcount:
                db.execute("INSERT INTO screen_observations (grid) VALUES (?)", (json.dumps(grid),))


def read_screen(db):
    return json.loads(db.execute("SELECT grid FROM screen WHERE id=1").fetchone()[0])


def write_cell(db, payload, *, lab):
    cell = payload.get("index")
    if type(cell) is not int or "color" not in payload or not valid_color(payload["color"]):
        raise Problem(422, "单格写入须有索引和色号")
    with transaction(db, write=True):
        grid = read_screen(db)
        if not 0 <= cell < len(grid):
            raise Problem(422, "格索引超出屏幕")
        if grid[cell] != payload["color"]:
            grid[cell] = payload["color"]
            encoded = json.dumps(grid)
            db.execute("UPDATE screen SET grid=? WHERE id=1", (encoded,))
            if lab:
                db.execute("INSERT INTO screen_observations (grid) VALUES (?)", (encoded,))
    return grid


class FaultControls:
    def __init__(self):
        self.lock = Lock()
        self.armed = None
        self.held = None


class ScreenHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, db_path, faults, **kwargs):
        self.db_path = db_path
        self.faults = faults
        super().__init__(*args, **kwargs)

    def dispatch(self, method, path, payload):
        with closing(open_db(self.db_path)) as db:
            if (method, path) == ("GET", "/screen"):
                return 200, {"grid": read_screen(db)}
            if (method, path) == ("POST", "/cell"):
                return 200, {"grid": write_cell(db, payload, lab=self.faults is not None)}
        raise Problem(404, "未找到屏端入口")

    def lab_request(self, method, path, payload):
        faults = self.faults
        if (method, path) == ("POST", "/lab/arm"):
            mode = payload.get("mode")
            if mode not in ("before", "after"):
                raise Problem(422, "指定 before 或 after")
            with faults.lock:
                if faults.armed or faults.held is not None:
                    raise Problem(409, "已有试验故障在办")
                faults.armed = mode
            return 200, {"armed": mode}
        if (method, path) == ("POST", "/lab/release"):
            with faults.lock:
                held, faults.held = faults.held, None
            if held is None:
                raise Problem(409, "没有停留中的写令")
            try:
                status, _ = self.dispatch("POST", "/cell", held)
            except Problem as exc:
                status = exc.status
            return 200, {"delivered_status": status}
        if (method, path) == ("GET", "/lab/state"):
            with faults.lock:
                state = {"armed": faults.armed, "held": faults.held is not None}
            with closing(open_db(self.db_path)) as db:
                state["trace"] = [json.loads(row[0]) for row in db.execute(
                    "SELECT grid FROM screen_observations ORDER BY id"
                )]
            return 200, state
        raise Problem(404, "未找到试验入口")

    def route(self, method, path, payload):
        faults = self.faults
        if faults is None:
            return self.dispatch(method, path, payload)
        if path.startswith("/lab/"):
            return self.lab_request(method, path, payload)
        if (method, path) != ("POST", "/cell"):
            return self.dispatch(method, path, payload)
        with faults.lock:
            mode, faults.armed = faults.armed, None
            if mode == "before":
                faults.held = payload
                return None
        reply = self.dispatch(method, path, payload)
        return None if mode == "after" else reply

    def do_GET(self):
        self.serve("GET")

    def do_POST(self):
        self.serve("POST")

    def serve(self, method):
        try:
            payload = {}
            if method == "POST":
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 128 * 1024:
                    raise Problem(422, "屏端请求长度无效")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise Problem(422, "屏端请求须为对象")
            reply = self.route(method, self.path, payload)
        except Problem as exc:
            reply = exc.status, {"error": str(exc)}
        except ValueError:
            reply = 422, {"error": "无法读取屏端 JSON"}
        if reply is None:
            self.close_connection = True
            return
        status, value = reply
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description="教室逐格屏")
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--initial", default='["blue",null]')
    parser.add_argument("--lab", action="store_true")
    args = parser.parse_args(argv)
    with closing(open_db(args.db)) as db:
        initialize_screen(db, json.loads(args.initial), lab=args.lab)
    handler = partial(ScreenHandler, db_path=args.db, faults=FaultControls() if args.lab else None)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(server.server_port, flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
