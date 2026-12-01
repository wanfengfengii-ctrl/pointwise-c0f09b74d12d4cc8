import json
from dataclasses import dataclass

from art.provenance import PaintRecord, read_cell_origins
from canvas.grid import Grid
from storage import Problem


REVISION_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS frame_revisions (
        id INTEGER PRIMARY KEY,
        frame_id TEXT NOT NULL REFERENCES frames(id),
        parent_id INTEGER REFERENCES frame_revisions(id),
        grid_json TEXT NOT NULL,
        UNIQUE (frame_id, id)
    )''',
)


@dataclass(frozen=True)
class FrameRevision:
    id: int
    frame_id: str
    parent_id: int | None
    grid: Grid
    origins: tuple[PaintRecord, ...]


def record_revision(db, frame_id, parent_id, grid):
    result = db.execute(
        'INSERT INTO frame_revisions (frame_id, parent_id, grid_json) VALUES (?, ?, ?)',
        (frame_id, parent_id, json.dumps(grid, separators=(',', ':'))),
    )
    return result.lastrowid


def _revision_row(db, frame_id, revision_id):
    row = db.execute(
        'SELECT parent_id, grid_json FROM frame_revisions WHERE frame_id = ? AND id = ?',
        (frame_id, revision_id),
    ).fetchone()
    if row is None:
        raise Problem(404, '未找到该画格的修订')
    return row


def read_revision(db, frame_id, revision_id):
    parent, encoded = _revision_row(db, frame_id, revision_id)
    return FrameRevision(
        revision_id, frame_id, parent, tuple(json.loads(encoded)), read_cell_origins(db, revision_id),
    )


def read_revision_grid(db, frame_id, revision_id):
    _, encoded = _revision_row(db, frame_id, revision_id)
    return tuple(json.loads(encoded))
