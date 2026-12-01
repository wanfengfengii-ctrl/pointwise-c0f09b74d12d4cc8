from dataclasses import dataclass

from shot.exposures import Exposure, read_exposures
from storage import Problem


SHEET_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS shot_sheets (
        id INTEGER PRIMARY KEY,
        shot_id TEXT NOT NULL REFERENCES shots(id),
        parent_id INTEGER REFERENCES shot_sheets(id),
        UNIQUE (shot_id, id)
    )''',
    '''CREATE TABLE IF NOT EXISTS sheet_exposures (
        sheet_id INTEGER NOT NULL REFERENCES shot_sheets(id),
        position INTEGER NOT NULL CHECK (position > 0),
        exposure_id INTEGER NOT NULL REFERENCES exposures(id),
        PRIMARY KEY (sheet_id, position),
        UNIQUE (sheet_id, exposure_id)
    )''',
)


@dataclass(frozen=True)
class ShotSheet:
    id: int
    shot_id: str
    parent_id: int | None
    exposures: tuple[Exposure, ...]


def record_sheet(db, shot_id, parent_id, exposures):
    cursor = db.execute('INSERT INTO shot_sheets (shot_id, parent_id) VALUES (?, ?)', (shot_id, parent_id))
    sheet_id = cursor.lastrowid
    db.executemany(
        'INSERT INTO sheet_exposures (sheet_id, position, exposure_id) VALUES (?, ?, ?)',
        ((sheet_id, position, exposure.id) for position, exposure in enumerate(exposures, 1)),
    )
    return ShotSheet(sheet_id, shot_id, parent_id, exposures)


def read_sheet(db, shot_id, sheet_id):
    row = db.execute(
        'SELECT parent_id FROM shot_sheets WHERE shot_id = ? AND id = ?', (shot_id, sheet_id),
    ).fetchone()
    if row is None:
        raise Problem(404, '未找到该镜头的工作谱')
    return ShotSheet(sheet_id, shot_id, row[0], read_exposures(db, sheet_id))
