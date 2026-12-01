from dataclasses import dataclass

from canvas.grid import CellEdit


PAINT_RECORD_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS paint_records (
        revision_id INTEGER NOT NULL REFERENCES frame_revisions(id),
        ordinal INTEGER NOT NULL CHECK (ordinal > 0),
        x INTEGER NOT NULL,
        y INTEGER NOT NULL,
        color TEXT,
        PRIMARY KEY (revision_id, ordinal)
    )''',
)


@dataclass(frozen=True)
class PaintRecord:
    revision_id: int
    ordinal: int
    x: int
    y: int
    color: str | None


def record_paint_edits(db, revision_id, edits: tuple[CellEdit, ...]):
    db.executemany(
        'INSERT INTO paint_records (revision_id, ordinal, x, y, color) VALUES (?, ?, ?, ?, ?)',
        ((revision_id, order, edit.x, edit.y, edit.color) for order, edit in enumerate(edits, 1)),
    )


def read_cell_origins(db, revision_id):
    rows = db.execute(
        '''WITH RECURSIVE ancestry(id, depth) AS (
               SELECT ?, 0
               UNION ALL
               SELECT r.parent_id, a.depth + 1
                 FROM ancestry AS a JOIN frame_revisions AS r ON r.id = a.id
                WHERE r.parent_id IS NOT NULL
           )
           SELECT p.revision_id, p.ordinal, p.x, p.y, p.color
             FROM ancestry AS a JOIN paint_records AS p ON p.revision_id = a.id
            ORDER BY a.depth, p.ordinal DESC''',
        (revision_id,),
    )
    origins = {}
    for row in rows:
        record = PaintRecord(*row)
        origins.setdefault((record.y, record.x), record)
    return tuple(origins[position] for position in sorted(origins))
