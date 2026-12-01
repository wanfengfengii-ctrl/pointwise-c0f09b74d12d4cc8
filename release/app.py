import argparse
import json
from contextlib import closing
from dataclasses import asdict
from functools import partial
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from art.frames import FRAME_SCHEMA, list_frames, read_frame
from art.pages import render_paint_form, show_revision, submit_paint_form
from art.paint import create_blank_frame, save_paint_batch
from art.provenance import PAINT_RECORD_SCHEMA
from art.revisions import REVISION_SCHEMA, read_revision
from canvas.boards import BOARD_SCHEMA, list_boards, read_board, register_board
from canvas.forms import show_board, show_board_options
from canvas.grid import CellEdit
from canvas.palettes import PALETTE_SCHEMA, read_palette, register_palette
from release.approve import approve_preview
from release.archive import COPY_SCHEMA, list_review_copies, read_review_copy
from release.pages import show_release_history, show_review_copy, show_review_print, submit_approval
from review.pages import show_preview
from review.previews import PREVIEW_SCHEMA, load_preview
from shot.exposures import EXPOSURE_SCHEMA
from shot.forms import show_shot_form, submit_shot_edit
from shot.sheets import SHEET_SCHEMA, read_sheet
from shot.shots import SHOT_SCHEMA, create_shot, edit_shot, list_shots, read_shot
from storage import Problem, open_db, transaction


SCHEMAS = (
    PALETTE_SCHEMA, BOARD_SCHEMA, FRAME_SCHEMA, REVISION_SCHEMA, PAINT_RECORD_SCHEMA,
    SHOT_SCHEMA, EXPOSURE_SCHEMA, SHEET_SCHEMA, PREVIEW_SCHEMA, COPY_SCHEMA,
    ('CREATE TABLE IF NOT EXISTS sample_batches (id TEXT PRIMARY KEY)',),
)
SAMPLE_PATH = Path(__file__).resolve().parents[1] / 'samples' / 'classroom.json'
MAX_BODY = 128 * 1024
STYLE = '''
:root { color-scheme: light; font: 16px/1.55 system-ui, sans-serif; color: #202321; background: #f3f2ea; }
* { box-sizing: border-box; }
body { margin: 0; }
header { background: #263b32; color: #fff; }
header nav, main { max-width: 66rem; margin: auto; padding: 1rem clamp(1rem, 4vw, 3rem); }
header a { color: #fff; margin-right: 1rem; }
main { padding-bottom: 3rem; }
h1 { font-size: clamp(1.6rem, 4vw, 2.4rem); line-height: 1.2; }
h2 { font-size: 1.15rem; }
a { color: #235346; text-underline-offset: .18em; }
section, fieldset, .beat { border: 1px solid #bfcbc0; background: #fffdf7; padding: 1rem; margin: 1rem 0; border-radius: .45rem; }
section > h2, .beat > h2 { margin-top: 0; }
legend { font-weight: 650; }
.controls { display: flex; align-items: end; gap: .8rem; flex-wrap: wrap; }
label { display: block; }
input, select, textarea, button { font: inherit; padding: .38rem .55rem; }
input, select, textarea { background: white; border: 1px solid #83978b; border-radius: .25rem; }
input[type=number] { width: 6rem; }
textarea { display: block; width: min(100%, 32rem); }
button { color: white; background: #285645; border: 1px solid #285645; border-radius: .25rem; cursor: pointer; }
table { border-collapse: collapse; background: #fffdf7; width: 100%; }
th, td { border-bottom: 1px solid #d4dbd1; text-align: left; padding: .5rem; }
.grid { display: grid; grid-template-columns: repeat(var(--columns), minmax(3.1rem, max-content)); gap: 2px; overflow: auto; width: fit-content; max-width: 100%; margin-block: .5rem; }
.cell { display: grid; place-items: center; min-height: 2.65rem; padding: .25rem; border: 1px solid #a0aaa0; font: .8rem/1.2 ui-monospace, monospace; }
.color-list { list-style: none; padding: 0; }
.swatch { display: inline-block; width: 1.1rem; height: 1.1rem; border: 1px solid #5d6962; vertical-align: middle; }
.beat-index { display: flex; flex-wrap: wrap; gap: .7rem; }
.empty { padding: 1rem; background: #fffdf7; }
@media print {
  :root { background: white; }
  header, .beat-index, .screen-only { display: none; }
  main { padding: 0; }
  .beat { break-inside: avoid; }
  .cell { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
}
'''


def initialize_project(db):
    with transaction(db, write=True):
        for statements in SCHEMAS:
            for statement in statements:
                db.execute(statement)
        if db.execute('SELECT 1 FROM sample_batches WHERE id = ?', ('classroom-v1',)).fetchone():
            return
        sample = json.loads(SAMPLE_PATH.read_text(encoding='utf-8'))
        for item in sample['palettes']:
            register_palette(db, item['id'], item['name'], item['colors'])
        for item in sample['boards']:
            register_board(db, item['id'], item['name'], item['width'], item['height'], item['palette_id'])
        for item in sample['frames']:
            frame = create_blank_frame(db, item['id'], item['board_id'])
            if item['edits']:
                save_paint_batch(db, frame.id, frame.head_id, [CellEdit(*edit) for edit in item['edits']])
        for item in sample['shots']:
            shot = create_shot(db, item['id'], item['board_id'])
            sheet_id = shot.sheet_id
            at = 1
            for frame_id, count in item['holds']:
                sheet = edit_shot(db, shot.id, sheet_id, 'insert', at=at, frame_id=frame_id, count=count)
                sheet_id = sheet.id
                at += count
        db.execute('INSERT INTO sample_batches (id) VALUES (?)', ('classroom-v1',))


def _home(db):
    boards = ''.join(
        f'<li><a href="/boards/{board.id}">{escape(board.name)}</a></li>' for board in list_boards(db)
    )
    frames = ''.join(f'<li><a href="/frames/{frame.id}">{escape(frame.id)}</a></li>' for frame in list_frames(db))
    shots = ''.join(f'<li><a href="/shots/{shot.id}">{escape(shot.id)}</a></li>' for shot in list_shots(db))
    options = show_board_options(db)
    return (
        '<h1>定格动画教室</h1>'
        f'<section><h2>画板规格</h2><ul>{boards}</ul></section>'
        f'<section><h2>源画</h2><ul>{frames}</ul><form method="post" action="/frames" class="controls">'
        '<label>新画格号 <input name="id" maxlength="48" required></label>'
        f'<label>规格 <select name="board_id">{options}</select></label><button>建立空白源画</button>'
        '</form></section>'
        f'<section><h2>镜头工作谱</h2><ul>{shots}</ul><form method="post" action="/shots" class="controls">'
        '<label>新镜头号 <input name="id" maxlength="48" required></label>'
        f'<label>规格 <select name="board_id">{options}</select></label><button>建立镜头</button>'
        '</form></section>'
    )


def _html(body, title='定格动画教室', status=200):
    document = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{escape(title)}</title><style>{STYLE}</style></head>'
        '<body><header><nav aria-label="工作台"><a href="/">工作台</a><a href="/copies">签出历史</a>'
        f'</nav></header><main>{body}</main></body></html>'
    )
    return status, 'text/html; charset=utf-8', document, {}


def _json(value, status=200):
    return status, 'application/json; charset=utf-8', json.dumps(value, ensure_ascii=False), {}


def _redirect(location):
    return 303, 'text/plain; charset=utf-8', '', {'Location': location}


def _path_record(text):
    if not text.isascii() or not text.isdecimal() or len(text) > 19:
        raise Problem(404, '未找到记录')
    number = int(text)
    if not 0 < number < 2**63:
        raise Problem(404, '未找到记录')
    return number


def _json_edits(payload):
    edits = payload.get('edits')
    if not isinstance(edits, list):
        raise Problem(422, 'edits 须为格修改数组')
    cells = []
    for edit in edits:
        if not isinstance(edit, dict) or not {'x', 'y', 'color'} <= edit.keys():
            raise Problem(422, '每项格修改须包含 x、y、color')
        cells.append(CellEdit(edit['x'], edit['y'], edit['color']))
    return cells


def _preview_response(db, shot_id, preview_id, api):
    if api:
        preview, beats = load_preview(db, shot_id, preview_id)
        return _json({'preview': asdict(preview), 'beats': [asdict(beat) for beat in beats]})
    return _html(show_preview(db, shot_id, preview_id), '工作预览')


def _route(db, method, parts, payload, api):
    match method, parts:
        case 'GET', [] if not api:
            return _html(_home(db))
        case 'GET', ['boards', board_id]:
            if api:
                board = read_board(db, board_id)
                return _json({**asdict(board), 'palette': asdict(read_palette(db, board.palette_id))})
            return _html(show_board(db, board_id), '画板规格')
        case 'POST', ['frames']:
            frame = create_blank_frame(db, payload.get('id'), payload.get('board_id'))
            return _json(asdict(frame), 201) if api else _redirect(f'/frames/{frame.id}')
        case 'GET', ['frames', frame_id]:
            if api:
                frame = read_frame(db, frame_id)
                revision = read_revision(db, frame.id, frame.head_id)
                return _json({'frame': asdict(frame), 'revision': asdict(revision)})
            return _html(render_paint_form(db, frame_id), '源画录入')
        case 'POST', ['frames', frame_id, 'paint']:
            if api:
                revision = save_paint_batch(db, frame_id, payload.get('parent'), _json_edits(payload))
                return _json(asdict(revision), 201)
            revision = submit_paint_form(db, frame_id, payload)
            return _redirect(f'/frames/{frame_id}/revisions/{revision.id}')
        case 'GET', ['frames', frame_id, 'revisions', key]:
            revision_id = _path_record(key)
            if api:
                return _json(asdict(read_revision(db, frame_id, revision_id)))
            return _html(show_revision(db, frame_id, revision_id), '原画修订')
        case 'POST', ['shots']:
            shot = create_shot(db, payload.get('id'), payload.get('board_id'))
            return _json(asdict(shot), 201) if api else _redirect(f'/shots/{shot.id}')
        case 'GET', ['shots', shot_id]:
            if api:
                shot = read_shot(db, shot_id)
                sheet = read_sheet(db, shot.id, shot.sheet_id)
                return _json({'shot': asdict(shot), 'sheet': asdict(sheet)})
            return _html(show_shot_form(db, shot_id), '镜头工作谱')
        case 'POST', ['shots', shot_id, 'edit']:
            if api:
                sheet = edit_shot(
                    db, shot_id, payload.get('sheet'), payload.get('action'),
                    frame_id=payload.get('frame_id'), at=payload.get('at'),
                    count=payload.get('count', 1), exposure_id=payload.get('exposure_id'),
                )
                return _json(asdict(sheet))
            submit_shot_edit(db, shot_id, payload)
            return _redirect(f'/shots/{shot_id}')
        case 'GET', ['shots', shot_id, 'preview']:
            return _preview_response(db, shot_id, None, api)
        case 'GET', ['shots', shot_id, 'preview', key]:
            return _preview_response(db, shot_id, _path_record(key), api)
        case 'POST', ['shots', shot_id, 'approve']:
            if api:
                return _json(asdict(approve_preview(db, shot_id, payload.get('preview'))), 201)
            copy = submit_approval(db, shot_id, payload)
            return _redirect(f'/copies/{copy.id}')
        case 'GET', ['copies']:
            if api:
                return _json([asdict(copy) for copy in list_review_copies(db)])
            return _html(show_release_history(db), '签出历史')
        case 'GET', ['copies', key]:
            copy_id = _path_record(key)
            if api:
                return _json(asdict(read_review_copy(db, copy_id)))
            return _html(show_review_copy(db, copy_id), f'看片 {copy_id}')
        case 'GET', ['copies', key, 'print'] if not api:
            copy_id = _path_record(key)
            return _html(show_review_print(db, copy_id), f'打印看片 {copy_id}')
        case _:
            raise Problem(404, '未找到办理入口')


class ClassroomHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, db_path, **kwargs):
        self.db_path = db_path
        super().__init__(*args, **kwargs)

    def do_GET(self):
        self._serve('GET')

    def do_POST(self):
        self._serve('POST')

    def _body(self, api):
        try:
            length = int(self.headers.get('Content-Length', ''), 10)
        except ValueError:
            raise Problem(400, '需要有效的 Content-Length') from None
        if length < 0:
            raise Problem(400, '请求正文长度无效')
        if length > MAX_BODY:
            raise Problem(413, '请求正文超过 128 KiB')
        expected = 'application/json' if api else 'application/x-www-form-urlencoded'
        if self.headers.get_content_type() != expected:
            raise Problem(415, f'请使用 {expected}')
        try:
            text = self.rfile.read(length).decode('utf-8')
            if api:
                payload = json.loads(text)
                if not isinstance(payload, dict):
                    raise Problem(422, 'JSON 请求须为对象')
                return payload
            fields = parse_qs(text, keep_blank_values=True, max_num_fields=32, errors='strict')
        except ValueError:
            raise Problem(422, '无法读取请求正文') from None
        if any(len(values) != 1 for values in fields.values()):
            raise Problem(422, '表单字段不能重复')
        return {key: values[0] for key, values in fields.items()}

    def _serve(self, method):
        api = False
        try:
            try:
                path = urlsplit(self.path).path
            except ValueError:
                raise Problem(400, '请求路径无效') from None
            parts = [item for item in path.split('/') if item]
            api = parts[:1] == ['api']
            if api:
                parts = parts[1:]
            payload = self._body(api) if method == 'POST' else {}
            with closing(open_db(self.db_path)) as db:
                reply = _route(db, method, parts, payload, api)
        except Problem as exc:
            if api:
                reply = _json({'error': str(exc), 'status': exc.status}, exc.status)
            else:
                reply = _html(f'<h1>办理未完成</h1><p>{escape(str(exc))}</p>', '办理未完成', exc.status)
        status, content_type, text, headers = reply
        data = text.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)


def create_server(db_path, port):
    handler = partial(ClassroomHandler, db_path=db_path)
    return ThreadingHTTPServer(('127.0.0.1', port), handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description='社区定格动画教室工作台')
    commands = parser.add_subparsers(dest='command', required=True)
    initialize = commands.add_parser('init', help='建立工作库或保留原库并检查样例批次')
    serve = commands.add_parser('serve', help='在回环地址启动浏览器工作台')
    for command in (initialize, serve):
        command.add_argument('--db', type=Path, required=True)
    serve.add_argument('--port', type=int, default=8080)
    args = parser.parse_args(argv)
    with closing(open_db(args.db)) as db:
        initialize_project(db)
    if args.command == 'init':
        print(f'工作库已就绪：{args.db}')
        return 0
    with create_server(args.db, args.port) as server:
        print(f'工作台 http://127.0.0.1:{server.server_port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
