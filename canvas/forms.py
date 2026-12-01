from html import escape

from canvas.boards import list_boards, read_board
from canvas.palettes import read_palette
from storage import Problem


def show_board_options(db, selected=None):
    options = []
    for board in list_boards(db):
        active = ' selected' if board.id == selected else ''
        label = f'{board.name}（{board.id}，{board.width}×{board.height}）'
        options.append(f'<option value="{escape(board.id)}"{active}>{escape(label)}</option>')
    return ''.join(options)


def render_palette_options(palette):
    colors = [f'<option value="{escape(code)}">{escape(code)}</option>' for code in palette.colors]
    return '<option value="">空白（清空）</option>' + ''.join(colors)


def form_integer(form, name, default=''):
    try:
        return int(form.get(name, default), 10)
    except (TypeError, ValueError):
        raise Problem(422, f'{name} 须为整数') from None


def render_grid(board, palette, grid):
    cells = []
    for index, color in enumerate(grid):
        x, y = index % board.width, index // board.width
        shade = palette.colors[color] if color is not None else '#f5f5f5'
        ink = '#151515'
        if color is not None:
            channels = [int(shade[i:i + 2], 16) for i in (1, 3, 5)]
            luminance = sum(weight * value for weight, value in zip((0.299, 0.587, 0.114), channels))
            ink = '#ffffff' if luminance < 122 else '#151515'
        label = color if color is not None else '空白'
        cells.append(
            f'<span class="cell" data-color="{escape(color or "")}" '
            f'aria-label="({x}, {y}) {escape(label)}" '
            f'style="background-color:{shade};color:{ink}">{escape(color or "·")}</span>'
        )
    return (
        f'<div class="grid" aria-label="{board.width} 列 {board.height} 行画面" '
        f'style="--columns:{board.width}">' + ''.join(cells) + '</div>'
    )


def show_board(db, board_id):
    board = read_board(db, board_id)
    palette = read_palette(db, board.palette_id)
    colors = ''.join(
        f'<li><span class="swatch" style="background-color:{shade}"></span> '
        f'{escape(code)} <code>{shade}</code></li>'
        for code, shade in palette.colors.items()
    )
    return (
        f'<h1>{escape(board.name)}</h1><p>规格 {escape(board.id)} · '
        f'{board.width} 列 × {board.height} 行 · {escape(palette.name)}</p>'
        f'<ul class="color-list">{colors}</ul>'
    )
