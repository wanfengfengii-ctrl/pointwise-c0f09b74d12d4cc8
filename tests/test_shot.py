from review.pages import show_preview
from shot.forms import submit_shot_edit
from shot.sheets import read_sheet
from shot.shots import edit_shot, read_shot
from tests.fixture import ClassroomCase


class ShotTest(ClassroomCase):
    def _read_lesson(self):
        shot = read_shot(self.db, 'lesson')
        return read_sheet(self.db, shot.id, shot.sheet_id)

    def _assert_incompatible(self, frame_id):
        prior = self._read_lesson()
        count = self.db.execute('SELECT count(*) FROM exposures').fetchone()[0]
        self.assert_problem(
            422, edit_shot, self.db, 'lesson', prior.id, 'insert', frame_id=frame_id, at=2, count=2,
        )
        self.assertEqual(self._read_lesson(), prior)
        self.assertEqual(self.db.execute('SELECT count(*) FROM exposures').fetchone()[0], count)

    def test_wrong_board(self):
        self._assert_incompatible('mini')

    def test_same_size_palette(self):
        self._assert_incompatible('wash')

    def test_stale_edit(self):
        prior = self._read_lesson()
        target = prior.exposures[0].id
        current = self.insert('lesson', 'red', 2)
        form = {'sheet': str(prior.id), 'action': 'remove', 'exposure_id': str(target)}
        self.assert_problem(409, submit_shot_edit, self.db, 'lesson', form)
        self.assertEqual(self._read_lesson(), current)
        self.assertEqual(current.exposures[:1] + current.exposures[2:], prior.exposures)

    def test_insert_remove_order(self):
        prior = self._read_lesson()
        inserted = self.insert('lesson', 'red', 1)
        revised = self.remove('lesson', prior.exposures[1].id)
        self.assertEqual(revised.exposures, (inserted.exposures[0], prior.exposures[0], prior.exposures[2]))
        _, beats = self.preview()
        self.assertEqual([beat.number for beat in beats], [1, 2, 3])
        self.assertEqual([beat.exposure_id for beat in beats], [e.id for e in revised.exposures])
        self.assertIn('第 3 拍', show_preview(self.db, 'lesson'))
        self.assertEqual(read_sheet(self.db, 'lesson', prior.id), prior)

    def test_invalid_hold_leaves_sheet(self):
        prior = self._read_lesson()
        self.assert_problem(422, self.insert, 'lesson', 'blue', 0, 2)
        self.assert_problem(422, self.insert, 'lesson', 'blue', 1, 0)
        self.assert_problem(422, self.remove, 'lesson', 999999)
        self.assertEqual(self._read_lesson(), prior)
