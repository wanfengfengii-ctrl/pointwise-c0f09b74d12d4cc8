from dataclasses import dataclass

from canvas.boards import Board
from storage import Problem


Grid = tuple[str | None, ...]


@dataclass(frozen=True)
class CellEdit:
    x: int
    y: int
    color: str | None


def empty_grid(board: Board) -> Grid:
    return (None,) * board.area


def validate_coordinate(board: Board, x, y):
    if type(x) is not int or type(y) is not int:
        raise Problem(422, '格坐标须为整数')
    if not (0 <= x < board.width and 0 <= y < board.height):
        raise Problem(422, f'格 ({x}, {y}) 超出 {board.width}×{board.height} 画板')


def apply_grid_edits(board: Board, grid: Grid, edits) -> Grid:
    cells = list(grid)
    for edit in edits:
        cells[edit.y * board.width + edit.x] = edit.color
    return tuple(cells)
