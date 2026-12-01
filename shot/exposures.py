from dataclasses import dataclass

from art.frames import read_frame
from storage import Problem


EXPOSURE_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS exposures (
        id INTEGER PRIMARY KEY,
        shot_id TEXT NOT NULL REFERENCES shots(id),
        frame_id TEXT NOT NULL REFERENCES frames(id)
    )''',
)


@dataclass(frozen=True)
class Exposure:
    id: int
    shot_id: str
    frame_id: str


def require_matching_board(db, board_id, frame_id):
    frame = read_frame(db, frame_id)
    if frame.board_id != board_id:
        raise Problem(422, '源画格与镜头的画板规格不同')
    return frame


def create_exposures(db, shot_id, frame_id, count):
    exposures = []
    for _ in range(count):
        cursor = db.execute('INSERT INTO exposures (shot_id, frame_id) VALUES (?, ?)', (shot_id, frame_id))
        exposures.append(Exposure(cursor.lastrowid, shot_id, frame_id))
    return tuple(exposures)


def read_exposures(db, sheet_id):
    rows = db.execute(
        '''SELECT e.id, e.shot_id, e.frame_id
             FROM sheet_exposures AS s JOIN exposures AS e ON e.id = s.exposure_id
            WHERE s.sheet_id = ? ORDER BY s.position''',
        (sheet_id,),
    )
    return tuple(Exposure(*row) for row in rows)


def remove_exposure(exposures, exposure_id):
    for position, exposure in enumerate(exposures):
        if exposure.id == exposure_id:
            return exposures[:position] + exposures[position + 1:]
    raise Problem(422, '该拍位不在当前工作谱中')
