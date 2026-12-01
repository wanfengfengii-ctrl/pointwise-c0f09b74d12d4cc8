from dataclasses import dataclass

from canvas.palettes import read_palette
from storage import Problem, require_code, transaction


BOARD_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS boards (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        width INTEGER NOT NULL CHECK (width > 0),
        height INTEGER NOT NULL CHECK (height > 0),
        palette_id TEXT NOT NULL REFERENCES palettes(id)
    )''',
)


@dataclass(frozen=True)
class Board:
    id: str
    name: str
    width: int
    height: int
    palette_id: str

    @property
    def area(self):
        return self.width * self.height


def register_board(db, board_id, name, width, height, palette_id):
    require_code(board_id, '规格号')
    require_code(palette_id, '色板号')
    if not isinstance(name, str) or not name.strip():
        raise Problem(422, '规格需要名称')
    for size in (width, height):
        if type(size) is not int or not 0 < size < 2**63:
            raise Problem(422, '画板宽高须为正整数')
    with transaction(db, write=True):
        read_palette(db, palette_id)
        if db.execute('SELECT 1 FROM boards WHERE id = ?', (board_id,)).fetchone():
            raise Problem(409, '规格号已登记')
        board = Board(board_id, name, width, height, palette_id)
        db.execute('INSERT INTO boards VALUES (?, ?, ?, ?, ?)', (board_id, name, width, height, palette_id))
        return board


def read_board(db, board_id):
    row = db.execute('SELECT * FROM boards WHERE id = ?', (board_id,)).fetchone()
    if row is None:
        raise Problem(404, '未找到画板规格')
    return Board(*row)


def list_boards(db):
    return tuple(Board(*row) for row in db.execute('SELECT * FROM boards ORDER BY id'))
