import re

from release.approve import approve_preview
from release.archive import list_review_copies, read_review_copy
from release.pages import show_review_copy, show_review_print
from review.pages import show_preview
from tests.fixture import ClassroomCase


class ReleaseTest(ClassroomCase):
    def test_stale_preview(self):
        preview, _ = self.preview()
        self.paint('blue', (0, 0, 'green'))
        self.assert_problem(409, approve_preview, self.db, 'lesson', preview.id)
        self.assertEqual(list_review_copies(self.db), ())

    def test_fixed_preview(self):
        preview, before = self.preview()
        changed = self.paint('blue', (0, 0, 'green'))
        _, fixed = self.preview('lesson', preview.id)
        self.assertEqual(fixed, before)
        self.assertEqual([beat.grid[0] for beat in fixed], ['blue', 'blue', 'red'])
        self.assertNotEqual(changed.id, fixed[0].revision_id)
        page = show_preview(self.db, 'lesson', preview.id)
        self.assertIn(f'data-revision="{fixed[0].revision_id}"', page)
        self.assertIn('data-color="blue"', page)
        self.assert_problem(409, approve_preview, self.db, 'lesson', preview.id)
        self.assertEqual(list_review_copies(self.db), ())

    def test_sheet_changed(self):
        preview, _ = self.preview()
        signed = approve_preview(self.db, 'lesson', preview.id)
        self.insert('lesson', 'red', 1)
        self.assert_problem(409, approve_preview, self.db, 'lesson', preview.id)
        self.assertEqual(list_review_copies(self.db), (signed,))

    def test_same_color(self):
        preview, old = self.preview()
        replacement = self.paint('blue', (0, 0, 'blue'))
        _, current = self.preview()
        self.assertEqual([beat.grid for beat in old], [beat.grid for beat in current])
        self.assertEqual(current[0].revision_id, replacement.id)
        self.assertNotEqual(old[0].revision_id, replacement.id)
        self.assert_problem(409, approve_preview, self.db, 'lesson', preview.id)
        self.assertEqual(list_review_copies(self.db), ())

    def test_reopen_copy(self):
        preview, beats = self.preview()
        copy = approve_preview(self.db, 'lesson', preview.id)
        self.paint('blue', (0, 0, 'green'))
        self.remove('lesson', beats[0].exposure_id)
        self.reopen()
        frozen = read_review_copy(self.db, copy.id)
        self.assertEqual(frozen.version, 1)
        self.assertEqual(frozen.beats, beats)
        self.assertEqual([beat.grid[0] for beat in frozen.beats], ['blue', 'blue', 'red'])
        self.assertEqual([beat.revision_id for beat in frozen.beats], [preview.revisions['blue']] * 2 + [preview.revisions['red']])

    def test_print_order(self):
        sheet = self.insert('lesson', 'red', 1)
        ordered_ids = [exposure.id for exposure in sheet.exposures]
        self.assertGreater(ordered_ids[0], ordered_ids[1])
        preview, beats = self.preview()
        copy = approve_preview(self.db, 'lesson', preview.id)
        self.paint('red', (0, 0, 'green'))
        self.remove('lesson', ordered_ids[0])
        self.insert('lesson', 'blue', 2)
        self.reopen()
        for show in (show_review_copy, show_review_print):
            page = show(self.db, copy.id)
            self.assertEqual([int(id_) for id_ in re.findall(r'data-exposure="(\d+)"', page)], ordered_ids)
            self.assertEqual([int(id_) for id_ in re.findall(r'data-revision="(\d+)"', page)], [beat.revision_id for beat in beats])
            self.assertEqual(re.findall(r'data-color="([a-z]+)"', page), ['red', 'blue', 'blue', 'red'])

    def test_unknown_copy(self):
        self.assert_problem(404, show_review_copy, self.db, 999999)
        self.assert_problem(404, show_review_print, self.db, 999999)

    def test_empty_shot(self):
        empty, beats = self.preview('empty')
        self.assertEqual(beats, ())
        self.assertIn('无可审拍位', show_preview(self.db, 'empty', empty.id))
        self.assert_problem(422, approve_preview, self.db, 'empty', empty.id)
        self.assertEqual(list_review_copies(self.db), ())

    def test_last_removed(self):
        sheet = self.insert('empty', 'blue', 1)
        old, _ = self.preview('empty')
        self.remove('empty', sheet.exposures[0].id)
        empty, beats = self.preview('empty')
        self.assertEqual(beats, ())
        self.assertIn('无可审拍位', show_preview(self.db, 'empty', empty.id))
        self.assert_problem(409, approve_preview, self.db, 'empty', old.id)
        self.assert_problem(422, approve_preview, self.db, 'empty', empty.id)
        self.assertEqual(list_review_copies(self.db), ())

    def test_preview_belongs_to_shot(self):
        preview, _ = self.preview()
        self.assert_problem(404, approve_preview, self.db, 'empty', preview.id)
        self.assertEqual(list_review_copies(self.db), ())
