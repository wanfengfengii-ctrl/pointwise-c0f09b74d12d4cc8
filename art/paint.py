from art.frames import advance_frame_head, read_frame, register_frame
from art.provenance import record_paint_edits
from art.revisions import read_revision, read_revision_grid, record_revision
from canvas.boards import read_board
from canvas.grid import CellEdit, apply_grid_edits, empty_grid, validate_coordinate
from canvas.palettes import read_palette, validate_color
from storage import Problem, require_record_number, transaction


def create_blank_frame(db, frame_id, board_id):
    with transaction(db, write=True):
        frame = register_frame(db, frame_id, board_id)
        board = read_board(db, board_id)
        revision = record_revision(db, frame.id, None, empty_grid(board))
        advance_frame_head(db, frame.id, None, revision)
        return read_frame(db, frame.id)


def save_paint_batch(db, frame_id, parent_id, edits):
    require_record_number(parent_id, '父修订号')
    with transaction(db, write=True):
        frame = read_frame(db, frame_id)
        if frame.head_id != parent_id:
            raise Problem(409, f'源画已改稿，当前修订为 {frame.head_id}')
        board = read_board(db, frame.board_id)
        palette = read_palette(db, board.palette_id)
        edits = tuple(edits)
        if not edits:
            raise Problem(422, '至少需要一条格修改')
        for edit in edits:
            if not isinstance(edit, CellEdit):
                raise Problem(422, '格修改须包含坐标和色号或空白')
            validate_coordinate(board, edit.x, edit.y)
            validate_color(palette, edit.color)
        grid = read_revision_grid(db, frame.id, parent_id)
        revision_id = record_revision(db, frame.id, parent_id, apply_grid_edits(board, grid, edits))
        record_paint_edits(db, revision_id, edits)
        advance_frame_head(db, frame.id, parent_id, revision_id)
        return read_revision(db, frame.id, revision_id)
