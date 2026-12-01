from html import escape

from canvas.boards import read_board
from canvas.forms import form_integer
from canvas.palettes import read_palette
from release.approve import approve_preview
from release.archive import list_review_copies, read_review_copy
from release.print_view import render_print_page
from review.pages import render_timeline


def submit_approval(db, shot_id, form):
    return approve_preview(db, shot_id, form_integer(form, 'preview'))


def show_review_copy(db, copy_id):
    copy = read_review_copy(db, copy_id)
    board = read_board(db, copy.board_id)
    palette = read_palette(db, board.palette_id)
    return (
        f'<h1>看片 {copy.id}</h1><p>镜头 {escape(copy.shot_id)} · 所审预览 {copy.preview_id}</p>'
        f'<p><a href="/copies/{copy.id}/print">打印页</a> · <a href="/copies">签出历史</a></p>'
        + render_timeline(board, palette, copy.beats)
    )


def show_review_print(db, copy_id):
    return render_print_page(db, read_review_copy(db, copy_id))


def show_release_history(db):
    copies = list_review_copies(db)
    if not copies:
        return '<h1>签出历史</h1><p>暂无看片。</p>'
    rows = ''.join(
        f'<tr><td><a href="/copies/{copy.id}">{copy.id}</a></td><td>{escape(copy.shot_id)}</td>'
        f'<td>{copy.preview_id}</td><td>{len(copy.beats)}</td></tr>'
        for copy in copies
    )
    return (
        '<h1>签出历史</h1><table><thead><tr><th>看片号</th><th>镜头</th>'
        '<th>预览号</th><th>拍数</th></tr></thead><tbody>' + rows + '</tbody></table>'
    )
