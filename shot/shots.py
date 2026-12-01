from dataclasses import dataclass

from canvas.boards import read_board
from shot.exposures import remove_exposure, require_matching_board
from shot.holds import insert_held_exposures
from shot.sheets import read_sheet, record_sheet
from storage import Problem, require_code, require_record_number, transaction


SHOT_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS shots (
        id TEXT PRIMARY KEY,
        board_id TEXT NOT NULL REFERENCES boards(id),
        sheet_id INTEGER REFERENCES shot_sheets(id)
    )''',
)


@dataclass(frozen=True)
class Shot:
    id: str
    board_id: str
    sheet_id: int


def create_shot(db, shot_id, board_id):
    require_code(shot_id, '镜头号')
    require_code(board_id, '规格号')
    with transaction(db, write=True):
        read_board(db, board_id)
        if db.execute('SELECT 1 FROM shots WHERE id = ?', (shot_id,)).fetchone():
            raise Problem(409, '镜头号已登记')
        db.execute('INSERT INTO shots (id, board_id) VALUES (?, ?)', (shot_id, board_id))
        sheet = record_sheet(db, shot_id, None, ())
        db.execute('UPDATE shots SET sheet_id = ? WHERE id = ?', (sheet.id, shot_id))
        return Shot(shot_id, board_id, sheet.id)


def read_shot(db, shot_id):
    row = db.execute('SELECT id, board_id, sheet_id FROM shots WHERE id = ?', (shot_id,)).fetchone()
    if row is None:
        raise Problem(404, '未找到镜头')
    return Shot(*row)


def list_shots(db):
    return tuple(Shot(*row) for row in db.execute('SELECT id, board_id, sheet_id FROM shots ORDER BY id'))


def edit_shot(db, shot_id, sheet_id, action, *, frame_id=None, at=None, count=1, exposure_id=None):
    require_record_number(sheet_id, '工作谱号')
    with transaction(db, write=True):
        shot = read_shot(db, shot_id)
        if shot.sheet_id != sheet_id:
            raise Problem(409, f'工作谱已改，当前谱号为 {shot.sheet_id}')
        sheet = read_sheet(db, shot.id, sheet_id)
        if action == 'insert':
            require_code(frame_id, '画格号')
            require_matching_board(db, shot.board_id, frame_id)
            exposures = insert_held_exposures(db, shot.id, sheet.exposures, frame_id, at, count)
        elif action == 'remove':
            require_record_number(exposure_id, '拍位号')
            exposures = remove_exposure(sheet.exposures, exposure_id)
        else:
            raise Problem(422, '请选择插入或移除拍位')
        updated = record_sheet(db, shot.id, sheet.id, exposures)
        db.execute('UPDATE shots SET sheet_id = ? WHERE id = ?', (updated.id, shot.id))
        return updated
