import json
import re
from contextlib import closing, contextmanager
from dataclasses import dataclass
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlencode

from release.app import create_server, initialize_project
from storage import open_db


@dataclass(frozen=True)
class Reply:
    status: int
    headers: dict[str, str]
    text: str

    def json(self):
        return json.loads(self.text)


class Client:
    def __init__(self, address):
        self.host, self.port = address

    def request(self, method, path, body=None, content_type=None):
        headers = {'Content-Type': content_type} if content_type else {}
        with closing(HTTPConnection(self.host, self.port, timeout=5)) as connection:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            return Reply(response.status, dict(response.getheaders()), response.read().decode('utf-8'))

    def get(self, path):
        return self.request('GET', path)

    def form(self, path, **fields):
        return self.request('POST', path, urlencode(fields).encode('ascii'), 'application/x-www-form-urlencoded')

    def post_json(self, path, fields):
        return self.request('POST', path, json.dumps(fields).encode('utf-8'), 'application/json')


@contextmanager
def running_classroom(db_path):
    with create_server(db_path, 0) as server:
        thread = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.05})
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join()


def hidden_number(page, name):
    match = re.search(r'name="' + re.escape(name) + r'" value="([0-9]+)"', page)
    if match is None:
        raise RuntimeError(f'未在原表单找到 {name}')
    return int(match.group(1))


def expect_status(reply, status):
    if reply.status != status:
        raise RuntimeError(f'预期 HTTP {status}，实得 {reply.status}：{reply.text[:300]}')
    return reply


def beat_summary(beats):
    return {'grids': [beat['grid'] for beat in beats], 'changed': [beat['changed'] for beat in beats]}


def main():
    with TemporaryDirectory(prefix='classroom-demo-') as directory:
        db_path = Path(directory) / 'classroom.sqlite3'
        with closing(open_db(db_path)) as db:
            initialize_project(db)
        with running_classroom(db_path) as address:
            artist, teacher = Client(address), Client(address)
            old_paint = expect_status(artist.get('/frames/blue'), 200)
            parent = hidden_number(old_paint.text, 'parent')
            old_page = expect_status(teacher.get('/shots/lesson/preview'), 200)
            old_preview = hidden_number(old_page.text, 'preview')
            fixed_path = f'/api/shots/lesson/preview/{old_preview}'
            original = expect_status(teacher.get(fixed_path), 200).json()
            expected = {'grids': [['blue', None], ['blue', None], ['red', None]], 'changed': [None, 0, 1]}
            actual = beat_summary(original['beats'])
            if actual != expected or len({beat['exposure_id'] for beat in original['beats']}) != 3:
                raise RuntimeError(f'样例逐拍结果不匹配：{actual}')
            expect_status(artist.form('/frames/blue/paint', parent=parent, edits='0,0,green'), 303)
            expect_status(artist.form('/frames/blue/paint', parent=parent, edits='1,0,red'), 409)
            expect_status(teacher.form('/shots/lesson/approve', preview=old_preview), 409)
            still_fixed = expect_status(teacher.get(fixed_path), 200).json()
            if still_fixed != original or expect_status(teacher.get('/api/copies'), 200).json() != []:
                raise RuntimeError('旧稿复翻或拒签后的签出历史不匹配')
            fresh = expect_status(teacher.get('/api/shots/lesson/preview'), 200).json()
            downstream_expected = {'grids': [['green', None], ['green', None], ['red', None]], 'changed': [None, 0, 1]}
            if beat_summary(fresh['beats']) != downstream_expected:
                raise RuntimeError('新预览未反映共享源改稿')
            issued = expect_status(teacher.form('/shots/lesson/approve', preview=fresh['preview']['id']), 303)
            copy_path = issued.headers['Location']
            signed = expect_status(teacher.get('/api' + copy_path), 200).json()
            if signed['beats'] != fresh['beats'] or signed['version'] != 1:
                raise RuntimeError('签出内容与所审新稿不一致')
            current = expect_status(artist.get('/frames/blue'), 200)
            expect_status(artist.form('/frames/blue/paint', parent=hidden_number(current.text, 'parent'), edits='0,0,red'), 303)
            work = expect_status(artist.get('/api/shots/lesson'), 200).json()['sheet']
            expect_status(artist.form('/shots/lesson/edit', sheet=work['id'], action='remove', exposure_id=work['exposures'][0]['id']), 303)
        with closing(open_db(db_path)) as db:
            initialize_project(db)
        with running_classroom(db_path) as address:
            reader = Client(address)
            reopened = expect_status(reader.get('/api' + copy_path), 200).json()
            print_view = expect_status(reader.get(copy_path + '/print'), 200).text
            if reopened != signed or re.findall(r'data-beat="([0-9]+)"', print_view) != ['1', '2', '3']:
                raise RuntimeError('重开领取或打印拍序与签出不一致')
            downstream_actual = beat_summary(reopened['beats'])
            if downstream_actual != downstream_expected:
                raise RuntimeError('重开领取的画面或变化数错误')
        print(f'旧预览 {old_preview} 拒签。重审签出看片 {signed["id"]}，重开领回三拍。')
        marker = {
            'case_id': 'N3',
            'input': {'board': '2×1', 'frames': ['blue', 'blue', 'red'], 'source_edit': [0, 0, 'green']},
            'expected': expected,
            'actual': actual,
            'downstream_expected': downstream_expected,
            'downstream_actual': downstream_actual,
            'code_paths': ['shot/holds.py', 'review/resolve.py', 'review/differences.py', 'review/timeline.py', 'release/approve.py', 'release/archive.py'],
            'oracle': '纸样只有左格变色。蓝、蓝、红和改稿后的绿、绿、红均应为首拍无前驱，随后 0、1。签出后改源改谱不改变原号。',
        }
        print('POINTWISE_SCENARIO ' + json.dumps(marker, ensure_ascii=False, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
