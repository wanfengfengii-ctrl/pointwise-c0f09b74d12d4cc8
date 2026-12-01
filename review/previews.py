from dataclasses import dataclass

from review.resolve import read_fixed_sources, resolve_working_sources
from review.timeline import build_timeline
from shot.sheets import read_sheet
from shot.shots import read_shot
from storage import Problem, transaction


PREVIEW_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS previews (
        id INTEGER PRIMARY KEY,
        shot_id TEXT NOT NULL,
        sheet_id INTEGER NOT NULL,
        FOREIGN KEY (shot_id, sheet_id) REFERENCES shot_sheets(shot_id, id)
    )''',
    '''CREATE TABLE IF NOT EXISTS preview_sources (
        preview_id INTEGER NOT NULL REFERENCES previews(id),
        frame_id TEXT NOT NULL,
        revision_id INTEGER NOT NULL,
        PRIMARY KEY (preview_id, frame_id),
        FOREIGN KEY (frame_id, revision_id) REFERENCES frame_revisions(frame_id, id)
    )''',
)


@dataclass(frozen=True)
class Preview:
    id: int
    shot_id: str
    sheet_id: int
    revisions: dict[str, int]


def create_preview(db, shot_id):
    with transaction(db, write=True):
        shot = read_shot(db, shot_id)
        sheet = read_sheet(db, shot.id, shot.sheet_id)
        revisions = resolve_working_sources(db, sheet)
        cursor = db.execute('INSERT INTO previews (shot_id, sheet_id) VALUES (?, ?)', (shot.id, sheet.id))
        preview_id = cursor.lastrowid
        db.executemany(
            'INSERT INTO preview_sources (preview_id, frame_id, revision_id) VALUES (?, ?, ?)',
            ((preview_id, frame_id, revision_id) for frame_id, revision_id in revisions.items()),
        )
        return Preview(preview_id, shot.id, sheet.id, revisions)


def read_preview(db, shot_id, preview_id):
    row = db.execute('SELECT sheet_id FROM previews WHERE shot_id = ? AND id = ?', (shot_id, preview_id)).fetchone()
    if row is None:
        raise Problem(404, '未找到该镜头的预览')
    revisions = dict(db.execute(
        'SELECT frame_id, revision_id FROM preview_sources WHERE preview_id = ? ORDER BY frame_id',
        (preview_id,),
    ))
    return Preview(preview_id, shot_id, row[0], revisions)


def read_preview_timeline(db, preview):
    sheet = read_sheet(db, preview.shot_id, preview.sheet_id)
    sources = read_fixed_sources(db, preview.revisions)
    return build_timeline(sheet, sources)


def load_preview(db, shot_id, preview_id=None):
    with transaction(db, write=preview_id is None):
        if preview_id is None:
            preview = create_preview(db, shot_id)
        else:
            preview = read_preview(db, shot_id, preview_id)
        return preview, read_preview_timeline(db, preview)
