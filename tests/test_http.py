from samples.requests import Client, hidden_number, running_classroom
from tests.fixture import ClassroomCase


class HttpTest(ClassroomCase):
    def test_browser_workflow(self):
        with running_classroom(self.path) as address:
            browser = Client(address)
            home = browser.get('/')
            self.assertEqual(home.status, 200)
            self.assertIn('/boards/desk', home.text)
            board = browser.get('/api/boards/desk')
            self.assertEqual(board.status, 200)
            self.assertEqual(board.json()['palette']['colors']['blue'], '#284fa0')
            self.assertEqual(browser.get('/boards/missing').status, 404)
            created = browser.form('/frames', id='paper', board_id='desk')
            self.assertEqual((created.status, created.headers['Location']), (303, '/frames/paper'))
            paint = browser.get('/frames/paper')
            parent = hidden_number(paint.text, 'parent')
            invalid = browser.form('/frames/paper/paint', parent=parent, edits='0,0,blue\n2,0,red')
            self.assertEqual(invalid.status, 422)
            current = browser.get('/api/frames/paper').json()
            self.assertEqual(current['frame']['head_id'], parent)
            self.assertEqual(current['revision']['grid'], [None, None])
            saved = browser.form('/frames/paper/paint', parent=parent, x=0, y=0, color='blue', edits='1,0,red')
            self.assertEqual(saved.status, 303)
            revision = browser.get(saved.headers['Location'])
            self.assertEqual(revision.status, 200)
            self.assertIn('第 2 条', revision.text)
            self.assertEqual(browser.form('/shots', id='new-shot', board_id='desk').status, 303)
            work = browser.get('/shots/new-shot')
            self.assertEqual(work.status, 200)
            sheet = hidden_number(work.text, 'sheet')
            inserted = browser.form('/shots/new-shot/edit', sheet=sheet, action='insert', frame_id='paper', at=1, count=2)
            self.assertEqual(inserted.status, 303)
            preview = browser.get('/shots/new-shot/preview')
            self.assertIn('第 2 拍', preview.text)
            self.assertIn('0 格变化', preview.text)
            signed = browser.form('/shots/new-shot/approve', preview=hidden_number(preview.text, 'preview'))
            self.assertEqual(signed.status, 303)
            copy = signed.headers['Location']
            self.assertIn('data-color="blue"', browser.get(copy).text)
            self.assertIn('打印页', browser.get(copy + '/print').text)
            self.assertIn(copy, browser.get('/copies').text)

    def test_two_windows_reject_stale_requests(self):
        with running_classroom(self.path) as address:
            first, second = Client(address), Client(address)
            work = first.get('/api/shots/lesson').json()['sheet']
            page = second.get('/shots/lesson')
            stale_sheet = hidden_number(page.text, 'sheet')
            target = hidden_number(page.text, 'exposure_id')
            new = first.post_json('/api/shots/lesson/edit', {
                'sheet': work['id'], 'action': 'insert', 'frame_id': 'red', 'at': 1,
            })
            self.assertEqual(new.status, 200)
            stale = second.form('/shots/lesson/edit', sheet=stale_sheet, action='remove', exposure_id=target)
            self.assertEqual(stale.status, 409)
            self.assertEqual(first.get('/api/shots/lesson').json()['sheet'], new.json())
            before = second.get('/shots/lesson/preview')
            preview_id = hidden_number(before.text, 'preview')
            art = first.get('/api/frames/blue').json()['frame']
            changed = first.post_json('/api/frames/blue/paint', {
                'parent': art['head_id'], 'edits': [{'x': 0, 'y': 0, 'color': 'blue'}],
            })
            self.assertEqual(changed.status, 201)
            self.assertEqual(second.form('/shots/lesson/approve', preview=preview_id).status, 409)
            self.assertEqual(first.get('/api/copies').json(), [])
            fixed = second.get(f'/api/shots/lesson/preview/{preview_id}').json()
            self.assertEqual(fixed['beats'][1]['revision_id'], art['head_id'])
            self.assertNotEqual(changed.json()['id'], art['head_id'])

    def test_http_errors_and_empty_preview(self):
        with running_classroom(self.path) as address:
            browser = Client(address)
            self.assertEqual(browser.get('/copies/1000/print').status, 404)
            self.assertEqual(browser.get('/api/shots/lesson/preview/1000').status, 404)
            preview = browser.get('/api/shots/empty/preview').json()
            self.assertEqual(preview['beats'], [])
            self.assertIn('无可审拍位', browser.get(f'/shots/empty/preview/{preview["preview"]["id"]}').text)
            refused = browser.post_json('/api/shots/empty/approve', {'preview': preview['preview']['id']})
            self.assertEqual(refused.status, 422)
            self.assertEqual(browser.get('/api/copies').json(), [])
            bad = browser.request('POST', '/api/shots', b'[]', 'application/json')
            self.assertEqual(bad.status, 422)
