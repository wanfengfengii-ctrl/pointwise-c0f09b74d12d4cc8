from html import escape

from art.frames import list_frames
from canvas.boards import read_board
from canvas.forms import form_integer
from shot.sheets import read_sheet
from shot.shots import edit_shot, read_shot


def show_shot_form(db, shot_id):
    shot = read_shot(db, shot_id)
    sheet = read_sheet(db, shot.id, shot.sheet_id)
    board = read_board(db, shot.board_id)
    action = f'/shots/{shot.id}/edit'
    hidden = f'<input type="hidden" name="sheet" value="{sheet.id}">'
    rows = []
    for number, exposure in enumerate(sheet.exposures, 1):
        rows.append(
            f'<tr><td>{number}</td><td>{exposure.id}</td>'
            f'<td><a href="/frames/{exposure.frame_id}">{escape(exposure.frame_id)}</a></td>'
            f'<td><form method="post" action="{action}">{hidden}'
            f'<input type="hidden" name="exposure_id" value="{exposure.id}">'
            '<button name="action" value="remove">移除</button></form></td></tr>'
        )
    table = '<p>工作谱暂无拍位。</p>'
    if rows:
        table = (
            '<table><thead><tr><th>拍号</th><th>拍位号</th><th>源画</th><th>操作</th></tr></thead>'
            '<tbody>' + ''.join(rows) + '</tbody></table>'
        )
    frames = list_frames(db, board.id)
    insert = '<p>本规格还没有源画，请先从首页建立。</p>'
    if frames:
        options = ''.join(f'<option value="{frame.id}">{escape(frame.id)}</option>' for frame in frames)
        insert = (
            f'<form method="post" action="{action}">{hidden}'
            '<fieldset><legend>插入拍位</legend><div class="controls">'
            f'<label>源画 <select name="frame_id">{options}</select></label>'
            f'<label>起插位置 <input type="number" name="at" min="1" max="{len(rows) + 1}" '
            f'value="{len(rows) + 1}" required></label>'
            '<label>持帧数 <input type="number" name="count" min="1" value="1" required></label>'
            '<button name="action" value="insert">插入</button></div></fieldset></form>'
        )
    return (
        f'<h1>镜头 {escape(shot.id)}</h1><p>工作谱 {sheet.id} · '
        f'<a href="/boards/{board.id}">{escape(board.name)}</a></p>'
        f'<p><a href="/shots/{shot.id}/preview">打开新预览</a></p>{table}{insert}'
    )


def submit_shot_edit(db, shot_id, form):
    sheet = form_integer(form, 'sheet')
    action = form.get('action')
    if action == 'insert':
        return edit_shot(
            db, shot_id, sheet, action, frame_id=form.get('frame_id'),
            at=form_integer(form, 'at'), count=form_integer(form, 'count', '1'),
        )
    if action == 'remove':
        return edit_shot(db, shot_id, sheet, action, exposure_id=form_integer(form, 'exposure_id'))
    return edit_shot(db, shot_id, sheet, action)
