import json
import subprocess
import sys
from contextlib import closing, contextmanager
from http.client import RemoteDisconnected
from pathlib import Path
from tempfile import TemporaryDirectory

from release.app import initialize_project
from samples.requests import Client, expect_status, running_classroom
from storage import open_db


START = ["blue", None]
BRIDGE = ["green", None]
TARGET = ["green", "red"]


def signed_sample(client):
    for frame_id, grid in (("trial-bridge", BRIDGE), ("trial-target", TARGET)):
        frame = expect_status(client.post_json("/api/frames", {"id": frame_id, "board_id": "desk"}), 201).json()
        edits = [{"x": index, "y": 0, "color": color} for index, color in enumerate(grid) if color is not None]
        expect_status(client.post_json(f"/api/frames/{frame_id}/paint", {"parent": frame["head_id"], "edits": edits}), 201)
    sheet = expect_status(client.get("/api/shots/empty"), 200).json()["sheet"]["id"]
    for at, frame_id in enumerate(("blue", "trial-bridge", "trial-target"), 1):
        sheet = expect_status(client.post_json("/api/shots/empty/edit", {
            "sheet": sheet, "action": "insert", "at": at, "frame_id": frame_id,
        }), 200).json()["id"]
    preview = expect_status(client.get("/api/shots/empty/preview"), 200).json()["preview"]["id"]
    signed = expect_status(client.form("/shots/empty/approve", preview=preview), 303)
    copy = expect_status(client.get("/api" + signed.headers["Location"]), 200).json()
    if copy["version"] != 1 or [beat["grid"] for beat in copy["beats"]] != [START, BRIDGE, TARGET]:
        raise RuntimeError("样例看片缺少三幅固定画面")
    return copy


@contextmanager
def running_screen(db_path, *, port=0, initial=None):
    command = [sys.executable, "-B", "-m", "release.trial_screen", "--lab",
               "--db", str(db_path), "--port", str(port)]
    if initial is not None:
        command.extend(("--initial", json.dumps(initial)))
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        try:
            ready = process.stdout.readline().strip()
            if not ready.isdecimal():
                raise RuntimeError("屏端未报告监听端口")
            yield ("127.0.0.1", int(ready))
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def screen_grid(client):
    return expect_status(client.get("/screen"), 200).json()["grid"]


def observation(client):
    return expect_status(client.get("/lab/state"), 200).json()


def write_without_reply(client, index, color):
    try:
        client.post_json("/cell", {"index": index, "color": color})
    except RemoteDisconnected:
        return
    raise RuntimeError("应由屏桩扣住本次格写响应")


def exercise():
    with TemporaryDirectory(prefix="classroom-trial-") as directory:
        root = Path(directory)
        workbench = root / "classroom.sqlite3"
        device = root / "screen.sqlite3"
        with closing(open_db(workbench)) as db:
            initialize_project(db)
        with running_classroom(workbench) as address:
            copy = signed_sample(Client(address))
        with running_screen(device) as address:
            screen = Client(address)
            expect_status(screen.post_json("/lab/arm", {"mode": "before"}), 200)
            write_without_reply(screen, 0, "green")
            while_held = screen_grid(screen)
            if not observation(screen)["held"] or while_held != START:
                raise RuntimeError("写前失答必须仍显示起幅")
            delivered = expect_status(screen.post_json("/lab/release", {}), 200).json()
            after_release = screen_grid(screen)
            if delivered["delivered_status"] != 200 or after_release != BRIDGE:
                raise RuntimeError("迟到的格写没有实际显示过渡幅")
            expect_status(screen.post_json("/lab/arm", {"mode": "after"}), 200)
            write_without_reply(screen, 1, "red")
            trace = observation(screen)["trace"]
            if screen_grid(screen) != TARGET or trace != [START, BRIDGE, TARGET]:
                raise RuntimeError("写后失答必须留下实际到达的画面")
        with running_screen(device, initial=START) as address:
            screen = Client(address)
            reopened = screen_grid(screen)
            if reopened != TARGET or observation(screen)["trace"] != trace:
                raise RuntimeError("屏端重开未保留实际画面")
        return {"copy_id": copy["id"], "exposures": [beat["exposure_id"] for beat in copy["beats"]],
                "while_held": while_held, "after_release": after_release, "observed": trace,
                "after_restart": reopened}


def main():
    print("POINTWISE_SCENARIO", json.dumps(exercise(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
