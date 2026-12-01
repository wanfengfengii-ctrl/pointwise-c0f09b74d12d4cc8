import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from art.frames import read_frame
from art.paint import save_paint_batch
from canvas.grid import CellEdit
from release.app import initialize_project
from review.previews import load_preview
from shot.shots import edit_shot, read_shot
from storage import Problem, open_db


class ClassroomCase(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix='classroom-test-')
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'classroom.sqlite3'
        self.db = open_db(self.path)
        self.addCleanup(lambda: self.db.close())
        initialize_project(self.db)

    def reopen(self):
        self.db.close()
        self.db = open_db(self.path)

    def assert_problem(self, status, action, *args, **kwargs):
        with self.assertRaises(Problem) as raised:
            action(*args, **kwargs)
        self.assertEqual(raised.exception.status, status, str(raised.exception))
        return str(raised.exception)

    def paint(self, frame_id, *edits):
        parent = read_frame(self.db, frame_id).head_id
        return save_paint_batch(self.db, frame_id, parent, [CellEdit(*edit) for edit in edits])

    def insert(self, shot_id, frame_id, at, count=1):
        sheet_id = read_shot(self.db, shot_id).sheet_id
        return edit_shot(self.db, shot_id, sheet_id, 'insert', frame_id=frame_id, at=at, count=count)

    def remove(self, shot_id, exposure_id):
        sheet_id = read_shot(self.db, shot_id).sheet_id
        return edit_shot(self.db, shot_id, sheet_id, 'remove', exposure_id=exposure_id)

    def preview(self, shot_id='lesson', preview_id=None):
        return load_preview(self.db, shot_id, preview_id)
