from html import escape

from canvas.boards import read_board
from canvas.forms import render_grid
from canvas.palettes import read_palette
from review.previews import load_preview
from shot.shots import read_shot


def render_timeline(board, palette, beats):
    if not beats:
        return '<p class="empty">无可审拍位。</p>'
    index = ' '.join(f'<a href="#beat-{beat.number}">{beat.number}</a>' for beat in beats)
    cards = []
    for beat in beats:
        delta = '无前驱' if beat.changed is None else f'{beat.changed} 格变化'
        machine_delta = '' if beat.changed is None else str(beat.changed)
        cards.append(
            f'<article id="beat-{beat.number}" class="beat" data-beat="{beat.number}" '
            f'data-exposure="{beat.exposure_id}" data-revision="{beat.revision_id}" '
            f'data-changed="{machine_delta}"><h2>第 {beat.number} 拍</h2>'
            f'<p>拍位 {beat.exposure_id} · 源画 {escape(beat.frame_id)} · '
            f'修订 {beat.revision_id} · {delta}</p>{render_grid(board, palette, beat.grid)}</article>'
        )
    return f'<nav class="beat-index" aria-label="按拍跳转">{index}</nav>' + ''.join(cards)


def render_preview_page(board, palette, preview, beats):
    sign = ''
    if beats:
        sign = (
            f'<form method="post" action="/shots/{preview.shot_id}/approve">'
            f'<input type="hidden" name="preview" value="{preview.id}">'
            '<button>签出所审预览</button></form>'
        )
    return (
        f'<h1>镜头 {escape(preview.shot_id)} · 预览 {preview.id}</h1>'
        f'<p>所审工作谱 {preview.sheet_id} · <a href="/shots/{preview.shot_id}">返回工作谱</a> · '
        f'<a href="/shots/{preview.shot_id}/preview/{preview.id}">复翻此预览</a></p>'
        f'{render_timeline(board, palette, beats)}{sign}'
    )


def show_preview(db, shot_id, preview_id=None):
    preview, beats = load_preview(db, shot_id, preview_id)
    shot = read_shot(db, shot_id)
    board = read_board(db, shot.board_id)
    palette = read_palette(db, board.palette_id)
    return render_preview_page(board, palette, preview, beats)
