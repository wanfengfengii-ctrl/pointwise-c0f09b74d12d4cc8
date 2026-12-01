import re
from dataclasses import dataclass

from storage import Problem, require_code, transaction


PALETTE_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS palettes (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL
    )''',
    '''CREATE TABLE IF NOT EXISTS palette_colors (
        palette_id TEXT NOT NULL REFERENCES palettes(id),
        code TEXT NOT NULL,
        shade TEXT NOT NULL,
        PRIMARY KEY (palette_id, code)
    )''',
)


@dataclass(frozen=True)
class Palette:
    id: str
    name: str
    colors: dict[str, str]


def register_palette(db, palette_id, name, colors):
    require_code(palette_id, '色板号')
    if not isinstance(name, str) or not name.strip():
        raise Problem(422, '色板需要名称')
    if not isinstance(colors, dict) or not colors:
        raise Problem(422, '色板至少需要一个色号')
    rows = []
    for code, shade in colors.items():
        require_code(code, '色号')
        if not isinstance(shade, str) or not re.fullmatch(r'#[0-9A-Fa-f]{6}', shade):
            raise Problem(422, f'色号 {code} 的显示色无效')
        rows.append((palette_id, code, shade.lower()))
    with transaction(db, write=True):
        if db.execute('SELECT 1 FROM palettes WHERE id = ?', (palette_id,)).fetchone():
            raise Problem(409, '色板号已登记')
        db.execute('INSERT INTO palettes (id, name) VALUES (?, ?)', (palette_id, name))
        db.executemany('INSERT INTO palette_colors VALUES (?, ?, ?)', rows)
        return read_palette(db, palette_id)


def read_palette(db, palette_id):
    row = db.execute('SELECT name FROM palettes WHERE id = ?', (palette_id,)).fetchone()
    if row is None:
        raise Problem(404, '未找到色板')
    colors = db.execute(
        'SELECT code, shade FROM palette_colors WHERE palette_id = ? ORDER BY code',
        (palette_id,),
    )
    return Palette(palette_id, row[0], dict(colors))


def validate_color(palette, color):
    if color is not None and (not isinstance(color, str) or color not in palette.colors):
        raise Problem(422, f'色号 {color!r} 不在当前色板中')
