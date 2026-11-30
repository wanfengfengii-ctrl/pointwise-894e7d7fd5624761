import json
import queue
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
DAY = json.loads((ROOT / 'samples' / 'workday.json').read_text(encoding='utf-8'))
NEW = json.loads((ROOT / 'samples' / 'reissue.json').read_text(encoding='utf-8'))


class ReaderMarkup(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.forms = []
        self.cells = []
        self.active_form = None
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form' and 'data-channel' in attrs:
            self.active_form = {'channel': attrs['data-channel'], 'action': attrs['action'],
                                'method': attrs['method'].upper(), 'fields': {}, 'tabindex': None}
            self.forms.append(self.active_form)
        elif tag == 'input' and self.active_form is not None:
            self.active_form['fields'][attrs['name']] = attrs['value']
        elif tag == 'button' and self.active_form is not None:
            self.active_form['tabindex'] = attrs.get('tabindex')
        elif tag == 'li' and 'data-state' in attrs:
            self.cells.append([int(attrs['data-row']), int(attrs['data-column']), attrs['data-state']])

    def handle_endtag(self, tag):
        if tag == 'form':
            self.active_form = None


def target(pair_id, row, column):
    return {'pair_id': pair_id, 'row': str(row), 'column': str(column)}


class HTTPTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='museum-tests-')
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / 'source.sqlite3'
        self.reader = Path(temp.name) / 'reader.sqlite3'
        self.process = None
        self.addCleanup(self.stop_server)
        self.start_server()

    def start_server(self, *, offline=False):
        command = [sys.executable, '-B', '-m', 'reader.server', '--reader', str(self.reader), '--port', '0']
        if offline:
            command.append('--offline')
        else:
            command.extend(['--source', str(self.source), '--sample', str(ROOT / 'samples' / 'workday.json')])
        self.process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        ready = queue.Queue()
        stream = self.process.stdout
        listener = threading.Thread(target=lambda: ready.put(stream.readline()), daemon=True)
        listener.start()
        try:
            line = ready.get(timeout=12)
        except queue.Empty:
            self.fail('server did not announce its loopback port')
        self.assertRegex(line, r'^LISTENING [0-9]+\n$', f'server startup output: {line!r}')
        self.url = f'http://127.0.0.1:{int(line.split()[1])}'

    def stop_server(self):
        process, self.process = self.process, None
        if process is None:
            return
        try:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        finally:
            process.stdout.close()

    def restart(self, *, offline=False):
        self.stop_server()
        self.start_server(offline=offline)

    def request(self, method, path, fields=None, *, status=200, want_json=False):
        data = None
        headers = {'Accept': 'application/json'} if want_json else {}
        if method == 'GET' and fields:
            path += '?' + urlencode(fields)
        elif method == 'POST':
            data = urlencode(fields or {}).encode('ascii')
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        request = Request(self.url + path, data=data, method=method, headers=headers)
        try:
            response = urlopen(request, timeout=6)
        except HTTPError as error:
            response = error
        with response:
            content = response.read().decode('utf-8')
            self.assertEqual(response.status, status, f'{method} {path}: {content[:500]}')
            mime = 'application/json' if want_json else 'text/html'
            self.assertEqual(response.headers.get_content_type(), mime)
        return json.loads(content) if want_json else content

    def api(self, method, path, fields=None, *, status=200):
        return self.request(method, path, fields, status=status, want_json=True)

    def submit(self, form, *, status=200, want_json=False):
        return self.request(form['method'], form['action'], form['fields'], status=status, want_json=want_json)

    def save(self, draft):
        return self.api('POST', '/save', draft, status=201)['revision_id']

    def issue(self, revision_id):
        return self.api('POST', '/issue', {'revision_id': revision_id}, status=201)

    def receive(self, issue):
        received = self.api('POST', '/intake', {'bundle': issue['bundle']})
        self.assertEqual(received, {'edition_id': issue['edition_id']})
        return received['edition_id']

    def received_draft(self, draft):
        return self.receive(self.issue(self.save(draft)))

    def pair(self, base_id, overlay_id):
        pair = self.api('POST', '/pair', {'base_id': base_id, 'overlay_id': overlay_id}, status=201)
        self.assertEqual((pair['base_id'], pair['overlay_id']), (base_id, overlay_id))
        return pair['pair_id']

    def workday(self):
        base_id = self.received_draft(DAY['drafts']['base'])
        overlay_id = self.received_draft(DAY['drafts']['overlay'])
        return base_id, overlay_id, self.pair(base_id, overlay_id)

    def page(self, pair_id):
        return self.request('GET', '/view', {'pair_id': pair_id})

    def sql(self, path, statement, args=()):
        with closing(sqlite3.connect(path)) as db, db:
            return db.execute(statement, args).fetchall()

    def counts(self, path, *tables):
        return tuple(self.sql(path, f'SELECT COUNT(*) FROM {name}')[0][0] for name in tables)
