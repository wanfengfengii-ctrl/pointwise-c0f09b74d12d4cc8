from art.frames import list_frames, read_frame
from art.pages import show_revision
from art.paint import create_blank_frame, save_paint_batch
from art.revisions import read_revision
from canvas.boards import read_board
from canvas.forms import show_board
from canvas.grid import CellEdit
from canvas.palettes import read_palette
from release.app import initialize_project
from tests.fixture import ClassroomCase


class ArtTest(ClassroomCase):
    def test_board_lookup(self):
        board = read_board(self.db, 'desk')
        palette = read_palette(self.db, board.palette_id)
        self.assertEqual((board.width, board.height), (2, 1))
        self.assertEqual(palette.colors, {'blue': '#284fa0', 'green': '#117447', 'red': '#ac352c'})
        self.assertIn('blue', show_board(self.db, 'desk'))
        self.assert_problem(404, show_board, self.db, 'unknown')

    def test_revision_reads(self):
        blank = create_blank_frame(self.db, 'paper', 'desk')
        first = self.paint('paper', (0, 0, 'blue'))
        second = self.paint('paper', (0, 0, 'red'))
        self.assertEqual(first.parent_id, blank.head_id)
        self.assertEqual(second.parent_id, first.id)
        old = read_revision(self.db, 'paper', first.id)
        new = read_revision(self.db, 'paper', second.id)
        self.assertEqual(old.grid, ('blue', None))
        self.assertEqual(new.grid, ('red', None))
        self.assertEqual([(r.revision_id, r.ordinal, r.color) for r in old.origins], [(first.id, 1, 'blue')])
        self.assertEqual([(r.revision_id, r.ordinal, r.color) for r in new.origins], [(second.id, 1, 'red')])

    def test_origins_untouched(self):
        old = self.paint('blue', (0, 0, 'blue'), (1, 0, 'green'))
        new = self.paint('blue', (0, 0, 'red'))
        self.assertEqual(new.grid, ('red', 'green'))
        self.assertEqual(new.origins[1], old.origins[1])
        self.assertEqual((new.origins[0].revision_id, new.origins[0].ordinal), (new.id, 1))
        self.assertIn(f'/frames/blue/revisions/{old.id}">修订 {old.id}', show_revision(self.db, 'blue', new.id))

    def test_wrong_frame(self):
        blue = read_frame(self.db, 'blue')
        self.assert_problem(404, read_revision, self.db, 'red', blue.head_id)
        self.assert_problem(404, read_revision, self.db, 'blue', 999999)

    def test_clear_source(self):
        old = self.paint('blue', (0, 0, 'green'))
        cleared = self.paint('blue', (0, 0, None))
        self.assertEqual(cleared.grid, (None, None))
        self.assertEqual(len(cleared.origins), 1)
        self.assertEqual((cleared.origins[0].revision_id, cleared.origins[0].color), (cleared.id, None))
        self.assertEqual(read_revision(self.db, 'blue', old.id).grid, ('green', None))

    def test_repeated_coordinate_keeps_entries(self):
        revision = self.paint('blue', (0, 0, 'red'), (0, 0, 'red'), (0, 0, None))
        records = self.db.execute(
            'SELECT ordinal, color FROM paint_records WHERE revision_id = ? ORDER BY ordinal', (revision.id,),
        ).fetchall()
        self.assertEqual(records, [(1, 'red'), (2, 'red'), (3, None)])
        self.assertEqual(revision.grid, (None, None))
        self.assertEqual(revision.origins[0].ordinal, 3)

    def _assert_rejected_batch(self, status, parent, edits):
        frame_before = read_frame(self.db, 'blue')
        revision_before = read_revision(self.db, 'blue', frame_before.head_id)
        counts_before = self._counts()
        self.assert_problem(status, save_paint_batch, self.db, 'blue', parent, edits)
        self.reopen()
        self.assertEqual(read_frame(self.db, 'blue'), frame_before)
        self.assertEqual(read_revision(self.db, 'blue', frame_before.head_id), revision_before)
        self.assertEqual(self._counts(), counts_before)

    def _counts(self):
        return self.db.execute('SELECT (SELECT count(*) FROM frame_revisions), (SELECT count(*) FROM paint_records)').fetchone()

    def test_out_of_board(self):
        parent = read_frame(self.db, 'blue').head_id
        self._assert_rejected_batch(422, parent, [CellEdit(0, 0, 'red'), CellEdit(2, 0, 'red')])

    def test_bad_color(self):
        parent = read_frame(self.db, 'blue').head_id
        self._assert_rejected_batch(422, parent, [CellEdit(1, 0, 'red'), CellEdit(0, 0, 'ochre')])

    def test_stale_parent(self):
        parent = read_frame(self.db, 'blue').head_id
        self.paint('blue', (0, 0, 'green'))
        self._assert_rejected_batch(409, parent, [CellEdit(1, 0, 'red')])

    def _check_reinitialize(self, reopen):
        initial = read_frame(self.db, 'blue')
        edited = self.paint('blue', (0, 0, 'green'))
        frames = list_frames(self.db)
        counts = self._counts()
        if reopen:
            self.reopen()
        initialize_project(self.db)
        self.assertEqual(list_frames(self.db), frames)
        self.assertEqual(self._counts(), counts)
        self.assertEqual(len(frames), 4)
        self.assertEqual(read_frame(self.db, 'blue').head_id, edited.id)
        self.assertEqual(read_revision(self.db, 'blue', initial.head_id).grid, ('blue', None))
        self.assertEqual(read_revision(self.db, 'blue', edited.id).grid, ('green', None))

    def test_reinitialize_preserves_edits(self):
        self._check_reinitialize(reopen=False)

    def test_reopen_reinitialize(self):
        self._check_reinitialize(reopen=True)
