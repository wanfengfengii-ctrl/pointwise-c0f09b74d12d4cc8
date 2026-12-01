from dataclasses import dataclass

from canvas.boards import read_board
from storage import Problem, require_code, transaction


FRAME_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS frames (
        id TEXT PRIMARY KEY,
        board_id TEXT NOT NULL REFERENCES boards(id),
        head_id INTEGER REFERENCES frame_revisions(id)
    )''',
)


@dataclass(frozen=True)
class Frame:
    id: str
    board_id: str
    head_id: int | None


def register_frame(db, frame_id, board_id):
    require_code(frame_id, '画格号')
    require_code(board_id, '规格号')
    with transaction(db, write=True):
        read_board(db, board_id)
        if db.execute('SELECT 1 FROM frames WHERE id = ?', (frame_id,)).fetchone():
            raise Problem(409, '画格号已登记')
        db.execute('INSERT INTO frames (id, board_id) VALUES (?, ?)', (frame_id, board_id))
        return Frame(frame_id, board_id, None)


def read_frame(db, frame_id):
    row = db.execute('SELECT id, board_id, head_id FROM frames WHERE id = ?', (frame_id,)).fetchone()
    if row is None:
        raise Problem(404, '未找到源画格')
    return Frame(*row)


def list_frames(db, board_id=None):
    query = 'SELECT id, board_id, head_id FROM frames WHERE head_id IS NOT NULL'
    parameters = ()
    if board_id is not None:
        query += ' AND board_id = ?'
        parameters = (board_id,)
    return tuple(Frame(*row) for row in db.execute(query + ' ORDER BY id', parameters))


def advance_frame_head(db, frame_id, old_head, revision_id):
    result = db.execute(
        'UPDATE frames SET head_id = ? WHERE id = ? AND head_id IS ?',
        (revision_id, frame_id, old_head),
    )
    if result.rowcount != 1:
        raise Problem(409, '源画已改稿，请重新打开当前修订')
