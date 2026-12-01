from art.frames import read_frame
from art.revisions import read_revision
from release.app import initialize_project
from release.approve import approve_preview
from release.archive import list_review_copies, read_review_copy
from shot.shots import read_shot
from tests.fixture import ClassroomCase


class WorkflowTest(ClassroomCase):
    def test_shared_edit_reapproval_and_late_shift_pickup(self):
        old, first = self.preview()
        source = read_frame(self.db, 'blue')
        changed = self.paint(source.id, (0, 0, 'green'))
        self.assert_problem(409, approve_preview, self.db, 'lesson', old.id)
        self.assertEqual(list_review_copies(self.db), ())
        fresh, second = self.preview()
        issued = approve_preview(self.db, 'lesson', fresh.id)
        self.assertEqual([beat.grid for beat in first], [('blue', None), ('blue', None), ('red', None)])
        self.assertEqual([beat.grid for beat in issued.beats], [('green', None), ('green', None), ('red', None)])
        self.assertEqual([beat.changed for beat in issued.beats], [None, 0, 1])
        self.assertEqual([beat.revision_id for beat in issued.beats[:2]], [changed.id, changed.id])
        self.assertEqual(issued.beats, second)
        last_sheet = self.insert('lesson', 'blue', 1)
        last_art = self.paint(source.id, (1, 0, 'red'))
        self.reopen()
        initialize_project(self.db)
        self.assertEqual(read_shot(self.db, 'lesson').sheet_id, last_sheet.id)
        self.assertEqual(read_frame(self.db, source.id).head_id, last_art.id)
        self.assertEqual(read_revision(self.db, source.id, source.head_id).grid, ('blue', None))
        self.assertEqual(read_review_copy(self.db, issued.id), issued)
        self.assertEqual(list_review_copies(self.db), (issued,))
