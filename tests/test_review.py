from review.pages import show_preview
from review.previews import read_preview, read_preview_timeline
from tests.fixture import ClassroomCase


class ReviewTest(ClassroomCase):
    def test_hold_and_difference(self):
        preview, beats = self.preview()
        self.assertEqual([beat.number for beat in beats], [1, 2, 3])
        self.assertEqual(len({beat.exposure_id for beat in beats}), 3)
        self.assertEqual([beat.frame_id for beat in beats], ['blue', 'blue', 'red'])
        self.assertEqual([beat.grid for beat in beats], [('blue', None), ('blue', None), ('red', None)])
        self.assertEqual([beat.changed for beat in beats], [None, 0, 1])
        self.assertEqual(preview.revisions['blue'], beats[0].revision_id)
        self.assertEqual(beats[0].revision_id, beats[1].revision_id)
        page = show_preview(self.db, 'lesson', preview.id)
        self.assertIn('0 格变化', page)
        self.assertIn('1 格变化', page)
        self.assertIn('无前驱', page)

    def test_remove_hold(self):
        old, before = self.preview()
        self.remove('lesson', before[0].exposure_id)
        _, after = self.preview()
        self.assertEqual([beat.exposure_id for beat in after], [before[1].exposure_id, before[2].exposure_id])
        self.assertEqual([beat.changed for beat in after], [None, 1])
        self.assertEqual(self.preview('lesson', old.id)[1], before)

    def test_adjacent_predecessor(self):
        self.insert('lesson', 'blue', 4)
        _, beats = self.preview()
        self.assertEqual([beat.grid[0] for beat in beats], ['blue', 'blue', 'red', 'blue'])
        self.assertEqual([beat.changed for beat in beats], [None, 0, 1, 1])

    def test_shared_revision(self):
        old, before = self.preview()
        changed = self.paint('blue', (1, 0, 'green'))
        new, after = self.preview()
        self.assertNotEqual(new.id, old.id)
        self.assertEqual([beat.revision_id for beat in after[:2]], [changed.id, changed.id])
        self.assertEqual([beat.grid for beat in after[:2]], [('blue', 'green'), ('blue', 'green')])
        self.assertEqual([beat.changed for beat in after], [None, 0, 2])
        self.assertEqual(read_preview_timeline(self.db, read_preview(self.db, 'lesson', old.id)), before)

    def test_unknown_preview(self):
        self.assert_problem(404, show_preview, self.db, 'lesson', 999999)
        self.assert_problem(404, show_preview, self.db, 'unknown')
        empty, _ = self.preview('empty')
        self.assert_problem(404, show_preview, self.db, 'lesson', empty.id)

    def test_same_color_origin_does_not_count(self):
        first, old = self.preview()
        self.paint('blue', (0, 0, 'blue'))
        second, new = self.preview()
        self.assertNotEqual(first.revisions, second.revisions)
        self.assertEqual([beat.grid for beat in old], [beat.grid for beat in new])
        self.assertEqual([beat.changed for beat in new], [None, 0, 1])
