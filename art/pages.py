import csv
from html import escape

from art.frames import read_frame
from art.paint import save_paint_batch
from art.revisions import read_revision
from canvas.boards import read_board
from canvas.forms import form_integer, render_grid, render_palette_options
from canvas.grid import CellEdit
from canvas.palettes import read_palette
from storage import Problem


def render_paint_form(db, frame_id):
    frame = read_frame(db, frame_id)
    board = read_board(db, frame.board_id)
    palette = read_palette(db, board.palette_id)
    revision = read_revision(db, frame.id, frame.head_id)
    history = ''.join(
        f'<li><a href="/frames/{frame.id}/revisions/{key}">修订 {key}</a></li>'
        for (key,) in db.execute(
            'SELECT id FROM frame_revisions WHERE frame_id = ? ORDER BY id DESC', (frame.id,),
        )
    )
    return (
        f'<h1>源画 {escape(frame.id)}</h1>'
        f'<p><a href="/boards/{board.id}">{escape(board.name)}</a> · 当前修订 {revision.id}</p>'
        f'{render_grid(board, palette, revision.grid)}'
        f'<form method="post" action="/frames/{frame.id}/paint">'
        f'<input type="hidden" name="parent" value="{revision.id}">'
        '<fieldset><legend>录入源画</legend><div class="controls">'
        f'<label>列 x <input type="number" name="x" min="0" max="{board.width - 1}"></label>'
        f'<label>行 y <input type="number" name="y" min="0" max="{board.height - 1}"></label>'
        f'<label>色号 <select name="color">{render_palette_options(palette)}</select></label></div>'
        '<label>批量录入，每行写 x,y,色号<textarea name="edits" rows="4" '
        'placeholder="0,0,blue"></textarea></label>'
        '<p>空色号清空原格。改动影响所有引用这张原画的拍位。</p>'
        '<button>保存整批</button></fieldset></form>'
        f'<h2>历史修订</h2><ul>{history}</ul>'
    )


def _batch_edits(text):
    try:
        for line, cells in enumerate(csv.reader(text.splitlines(), strict=True), 1):
            if not cells or (len(cells) == 1 and not cells[0].strip()):
                continue
            if len(cells) != 3:
                raise Problem(422, f'批量第 {line} 行需要 x,y,色号')
            x, y, color = (value.strip() for value in cells)
            try:
                yield CellEdit(int(x, 10), int(y, 10), color or None)
            except ValueError:
                raise Problem(422, f'批量第 {line} 行的坐标须为整数') from None
    except csv.Error as exc:
        raise Problem(422, f'无法读取批量录入：{exc}') from None


def submit_paint_form(db, frame_id, form):
    edits = []
    if any(form.get(field, '').strip() for field in ('x', 'y', 'color')):
        edits.append(CellEdit(form_integer(form, 'x'), form_integer(form, 'y'), form.get('color') or None))
    edits.extend(_batch_edits(form.get('edits', '')))
    return save_paint_batch(db, frame_id, form_integer(form, 'parent'), edits)


def show_revision(db, frame_id, revision_id):
    revision = read_revision(db, frame_id, revision_id)
    frame = read_frame(db, frame_id)
    board = read_board(db, frame.board_id)
    palette = read_palette(db, board.palette_id)
    parent = '初始空稿'
    if revision.parent_id is not None:
        parent = f'<a href="/frames/{frame.id}/revisions/{revision.parent_id}">父修订 {revision.parent_id}</a>'
    if revision.origins:
        rows = ''.join(
            f'<tr><td>({record.x}, {record.y})</td><td>{escape(record.color or "空白")}</td>'
            f'<td><a href="/frames/{frame.id}/revisions/{record.revision_id}">'
            f'修订 {record.revision_id}</a> · 第 {record.ordinal} 条</td></tr>'
            for record in revision.origins
        )
        origins = '<table><thead><tr><th>格</th><th>值</th><th>原画录入</th></tr></thead><tbody>' + rows + '</tbody></table>'
    else:
        origins = '<p>尚无原画录入记录。</p>'
    return (
        f'<h1>源画 {escape(frame.id)} · 修订 {revision.id}</h1><p>{parent}</p>'
        f'{render_grid(board, palette, revision.grid)}{origins}'
        f'<p><a href="/frames/{frame.id}">打开当前源画</a></p>'
    )
