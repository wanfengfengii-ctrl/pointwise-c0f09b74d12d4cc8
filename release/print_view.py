from html import escape

from canvas.boards import read_board
from canvas.palettes import read_palette
from release.archive import ReviewCopy
from review.pages import render_timeline


def render_print_page(db, copy: ReviewCopy):
    board = read_board(db, copy.board_id)
    palette = read_palette(db, board.palette_id)
    return (
        f'<h1>看片 {copy.id} · 打印页</h1><p>镜头 {escape(copy.shot_id)} · '
        f'所审预览 {copy.preview_id} · 规格 {escape(board.name)}</p>'
        '<p class="screen-only">可用浏览器的打印命令打印本页。</p>'
        + render_timeline(board, palette, copy.beats)
    )
