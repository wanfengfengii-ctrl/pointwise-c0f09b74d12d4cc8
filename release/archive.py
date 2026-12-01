import json
from dataclasses import asdict, dataclass

from review.timeline import ReviewBeat
from storage import Problem


COPY_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS review_copies (
        id INTEGER PRIMARY KEY,
        version INTEGER NOT NULL CHECK (version = 1),
        shot_id TEXT NOT NULL REFERENCES shots(id),
        board_id TEXT NOT NULL REFERENCES boards(id),
        preview_id INTEGER NOT NULL REFERENCES previews(id),
        beats_json TEXT NOT NULL
    )''',
)


@dataclass(frozen=True)
class ReviewCopy:
    id: int
    version: int
    shot_id: str
    board_id: str
    preview_id: int
    beats: tuple[ReviewBeat, ...]


def save_review_copy(db, shot, preview, beats):
    encoded = json.dumps([asdict(beat) for beat in beats], separators=(',', ':'))
    cursor = db.execute(
        '''INSERT INTO review_copies (version, shot_id, board_id, preview_id, beats_json)
           VALUES (1, ?, ?, ?, ?)''',
        (shot.id, shot.board_id, preview.id, encoded),
    )
    return ReviewCopy(cursor.lastrowid, 1, shot.id, shot.board_id, preview.id, beats)


def _decode_copy(row):
    copy_id, version, shot_id, board_id, preview_id, encoded = row
    beats = []
    for fields in json.loads(encoded):
        fields['grid'] = tuple(fields['grid'])
        beats.append(ReviewBeat(**fields))
    return ReviewCopy(copy_id, version, shot_id, board_id, preview_id, tuple(beats))


def read_review_copy(db, copy_id):
    row = db.execute(
        'SELECT id, version, shot_id, board_id, preview_id, beats_json FROM review_copies WHERE id = ?',
        (copy_id,),
    ).fetchone()
    if row is None:
        raise Problem(404, '未找到看片号')
    return _decode_copy(row)


def list_review_copies(db):
    rows = db.execute(
        'SELECT id, version, shot_id, board_id, preview_id, beats_json FROM review_copies ORDER BY id',
    )
    return tuple(_decode_copy(row) for row in rows)
