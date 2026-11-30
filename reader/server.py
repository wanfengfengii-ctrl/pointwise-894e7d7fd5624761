import argparse
import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qsl, urlencode, urlsplit

from claims.receipts import ReceiptStore
from claims.routes import handle_confirm, handle_receipt, receipt_data, render_receipt
from drafts.catalog import Catalog
from drafts.forms import handle_save, render_draft_form
from drafts.storage import RevisionStore
from editions.envelope import decode_edition
from editions.intake import intake_edition
from editions.issue import get_issued_edition, issue_edition
from editions.records import EditionStore
from pairs.records import PairStore
from pairs.registration import register_pair
from reader.confirmation import select_cell
from reader.forms import parse_selection_target
from reader.page import document, open_reader_page, render_single_edition


_SOURCE_ROUTES = {('GET', '/drafts/new'), ('POST', '/save'), ('POST', '/issue'), ('GET', '/issued')}
_MAX_FORM_BYTES = 4_000_000


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    content_type: str
    body: str


def _html(status, body):
    return Response(status, 'text/html; charset=utf-8', body)


def _json(status, data):
    return Response(status, 'application/json; charset=utf-8', json.dumps(data, ensure_ascii=False))


def _error(status, message, want_json):
    if want_json:
        return _json(status, {'error': message})
    return _html(status, document('无法办理', f'<p role="alert">{escape(message)}</p>'))


def _reply(status, data, title, body, want_json):
    if want_json:
        return _json(status, data)
    return _html(status, document(title, body))


def _required(fields, name):
    value = fields.get(name, '').strip()
    if not value:
        raise ValueError(f'missing_{name}')
    return value


def _parse_fields(text):
    fields = {}
    for name, value in parse_qsl(text, keep_blank_values=True, strict_parsing=True,
                                 errors='strict', max_num_fields=16):
        if not name or name in fields:
            raise ValueError('invalid_form_fields')
        fields[name] = value
    return fields


@contextmanager
def _connect(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA foreign_keys = ON')
        yield db


def _form(action, method, fields, button):
    inputs = []
    for name, label in fields:
        if name == 'bundle':
            control = '<textarea name="bundle" rows="5" required></textarea>'
        else:
            control = f'<input name="{name}" required>'
        inputs.append(f'<label>{label} {control}</label>')
    return (f'<form method="{method}" action="{action}">{"".join(inputs)}'
            f'<button type="submit">{button}</button></form>')


def _home(source_enabled):
    if source_enabled:
        source = ('<h2>制图与发行</h2><p><a href="/drafts/new">录入纸格草图</a></p>'
                  + _form('/issue', 'post', [('revision_id', '修订号')], '发行图件')
                  + _form('/issued', 'get', [('edition_id', '发行原号')], '取回发行件')
                  + _form('/source/stop', 'post', [], '停用原稿与发行入口'))
    else:
        source = '<p>原稿和发行入口已停用。</p>'
    return document('社区自然馆', (
        source + '<h2>点收与阅图</h2>'
        + _form('/intake', 'post', [('bundle', '独立发行件')], '点收')
        + _form('/pair', 'post', [('base_id', '底图原号'), ('overlay_id', '观察片原号')], '登记固定对')
        + _form('/single', 'get', [('edition_id', '已收原号')], '打开单层图')
        + _form('/view', 'get', [('pair_id', '固定对号')], '打开固定叠图')
        + '<h2>历史领件</h2>' + _form('/receipt', 'get', [('receipt_id', '领件号')], '读取原回执')
    ))


def _number_notice(label, number):
    return f'<p>{label} <code>{escape(number)}</code></p>'


class _Application:
    def __init__(self, source_path, reader_path, source_enabled):
        self.source_path = source_path
        self.reader_path = reader_path
        self.source_enabled = source_enabled

    def dispatch(self, method, path, fields, want_json=False):
        route = method, path
        try:
            if route == ('GET', '/'):
                return _html(200, _home(self.source_enabled))
            if route == ('POST', '/source/stop'):
                self.source_enabled = False
                return _reply(200, {'source_enabled': False}, '原稿端已停用',
                              '<p><a href="/">继续办理实收图件</a></p>', want_json)
            if route in _SOURCE_ROUTES:
                if not self.source_enabled:
                    return _error(503, 'source_offline', want_json)
                with _connect(self.source_path) as db:
                    return self._source(route, fields, want_json, db)
            with _connect(self.reader_path) as db:
                return self._reader(route, fields, want_json, db)
        except KeyError as exc:
            return _error(404, str(exc.args[0]), want_json)
        except ValueError as exc:
            return _error(422, str(exc), want_json)

    def _source(self, route, fields, want_json, db):
        catalog = Catalog(db)
        revisions = RevisionStore(db)
        issued = EditionStore(db)
        if route == ('GET', '/drafts/new'):
            return _html(200, document('编辑原稿', render_draft_form(catalog)))
        if route == ('POST', '/save'):
            try:
                revision = handle_save(catalog, revisions, fields)
            except ValueError as exc:
                if want_json:
                    raise
                return _html(422, document('编辑原稿', render_draft_form(catalog, fields, str(exc))))
            return _reply(201, {'revision_id': revision.revision_id}, '原稿已保存',
                          _number_notice('修订号', revision.revision_id), want_json)
        if route == ('POST', '/issue'):
            edition, bundle = issue_edition(revisions, issued, _required(fields, 'revision_id'))
            status = 201
        else:
            bundle = get_issued_edition(issued, _required(fields, 'edition_id'))
            edition = decode_edition(bundle)
            status = 200
        data = {'edition_id': edition.edition_id, 'revision_id': edition.revision_id, 'bundle': bundle}
        body = (_number_notice('发行原号', edition.edition_id) + _number_notice('原修订', edition.revision_id)
                + f'<label>独立发行件<textarea readonly rows="8">{escape(bundle)}</textarea></label>')
        return _reply(status, data, '固定发行件', body, want_json)

    def _reader(self, route, fields, want_json, db):
        received = EditionStore(db)
        pairs = PairStore(db)
        receipts = ReceiptStore(db)
        if route == ('POST', '/intake'):
            edition_id = intake_edition(received, _required(fields, 'bundle'))
            return _reply(200, {'edition_id': edition_id}, '点收完成',
                          _number_notice('实收原号', edition_id), want_json)
        if route == ('POST', '/pair'):
            pair = register_pair(received, pairs, _required(fields, 'base_id'), _required(fields, 'overlay_id'))
            data = {'pair_id': pair.pair_id, 'base_id': pair.base_id, 'overlay_id': pair.overlay_id}
            view_link = '/view?' + urlencode({'pair_id': pair.pair_id})
            body = _number_notice('固定对号', pair.pair_id) + f'<p><a href="{escape(view_link)}">打开固定叠图</a></p>'
            return _reply(201, data, '固定对已登记', body, want_json)
        if route == ('GET', '/single'):
            return _html(200, render_single_edition(received, _required(fields, 'edition_id')))
        if route == ('GET', '/view'):
            return _html(200, open_reader_page(received, pairs, _required(fields, 'pair_id')))
        if route == ('POST', '/select'):
            status, body = select_cell(received, pairs, parse_selection_target(fields))
            return _html(status, body)
        if route == ('POST', '/confirm'):
            receipt = handle_confirm(received, pairs, receipts, fields)
            return _reply(201, receipt_data(receipt), '正式领件已确认', render_receipt(receipt), want_json)
        if route == ('GET', '/receipt'):
            receipt = handle_receipt(receipts, _required(fields, 'receipt_id'))
            return _reply(200, receipt_data(receipt), '原领件回执', render_receipt(receipt), want_json)
        raise KeyError('route_not_found')


def build_application(source_path, reader_path, *, source_enabled=True, sample_catalog=None):
    if source_path is not None and Path(source_path).resolve() == Path(reader_path).resolve():
        raise ValueError('source_and_reader_must_differ')
    if source_enabled:
        with _connect(source_path) as db:
            catalog = Catalog(db)
            catalog.initialize()
            RevisionStore(db).initialize()
            EditionStore(db).initialize(issued=True)
            if sample_catalog is not None:
                catalog.import_sample_catalog(sample_catalog)
    with _connect(reader_path) as db:
        EditionStore(db).initialize(received=True)
        PairStore(db).initialize()
        ReceiptStore(db).initialize()
    return _Application(source_path, reader_path, source_enabled)


def run_server(application, port=8000):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _fields(self, method, query):
            if method == 'GET':
                return _parse_fields(query)
            if self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                raise ValueError('expected_urlencoded_form')
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 <= length <= _MAX_FORM_BYTES:
                raise ValueError('invalid_form_size')
            return _parse_fields(self.rfile.read(length).decode('utf-8'))

        def _dispatch(self, method):
            want_json = 'application/json' in self.headers.get('Accept', '')
            try:
                target = urlsplit(self.path)
                fields = self._fields(method, target.query)
                response = application.dispatch(method, target.path, fields, want_json)
            except ValueError as exc:
                response = _error(422, str(exc), want_json)
            body = response.body.encode('utf-8')
            self.send_response(response.status)
            self.send_header('Content-Type', response.content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._dispatch('GET')

        def do_POST(self):
            self._dispatch('POST')

    with HTTPServer(('127.0.0.1', port), Handler) as server:
        print(f'LISTENING {server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


def _load_sample(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _demo():
    samples = Path(__file__).resolve().parent.parent / 'samples'
    day = _load_sample(samples / 'workday.json')
    revised = _load_sample(samples / 'reissue.json')
    with TemporaryDirectory(prefix='museum-reader-') as directory:
        source = Path(directory) / 'source.sqlite3'
        reader = Path(directory) / 'reader.sqlite3'
        app = build_application(source, reader, sample_catalog=day['catalog'])

        def call(path, fields, status, method='POST', want_json=True):
            response = app.dispatch(method, path, fields, want_json)
            if response.status != status:
                raise RuntimeError(f'{path} expected {status}, received {response.status}: {response.body}')
            return json.loads(response.body) if want_json else response.body

        def receive(draft):
            revision = call('/save', draft, 201)
            issued = call('/issue', revision, 201)
            return call('/intake', {'bundle': issued['bundle']}, 200)['edition_id']

        base_id = receive(day['drafts']['base'])
        overlay_id = receive(day['drafts']['overlay'])
        pair = call('/pair', {'base_id': base_id, 'overlay_id': overlay_id}, 201)['pair_id']
        call('/source/stop', {}, 200)
        view = call('/view', {'pair_id': pair}, 200, 'GET', False)
        if 'data-state="blocked" data-row="1" data-column="2"' not in view:
            raise RuntimeError('display did not preserve the opaque cell')
        target = {'pair_id': pair, 'row': '1', 'column': '1'}
        preview = call('/select', target, 200, want_json=False)
        if f'data-specimen="S" data-source="{base_id}"' not in preview:
            raise RuntimeError('visible base specimen missing from selection')
        original = call('/confirm', target, 201)
        rejected = call('/confirm', dict(target, column='2'), 422)
        upper = call('/confirm', dict(target, column='3'), 201)
        app = build_application(source, reader)
        new_id = receive(revised['overlay'])
        new_pair = call('/pair', {'base_id': base_id, 'overlay_id': new_id}, 201)['pair_id']
        app = build_application(None, reader, source_enabled=False)
        newer = call('/confirm', dict(target, pair_id=new_pair), 201)
        readback = call('/receipt', {'receipt_id': original['receipt_id']}, 200, 'GET')
        if (original['specimen_id'], original['source_id'], upper['specimen_id'], upper['source_id'],
                newer['specimen_id'], newer['source_id']) != ('S', base_id, 'K', overlay_id, 'M', new_id):
            raise RuntimeError('issued layers supplied the wrong specimens')
        if rejected != {'error': 'cell_not_selectable'} or readback != original:
            raise RuntimeError('rejection or receipt readback disagrees with the original pair')
        print(json.dumps({'original': original, 'hidden': rejected, 'upper': upper,
                          'current': newer, 'readback': readback}, ensure_ascii=False, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser(description='社区自然馆阅图台')
    parser.add_argument('--source', type=Path)
    parser.add_argument('--reader', type=Path)
    parser.add_argument('--sample', type=Path)
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--demo', action='store_true')
    args = parser.parse_args(argv)
    if args.demo:
        _demo()
        return 0
    if args.reader is None or (args.source is None and not args.offline):
        parser.error('provide --reader and either --source or --offline')
    if args.sample and args.offline:
        parser.error('--sample requires an enabled source')
    if not 0 <= args.port <= 65535:
        parser.error('--port must be between 0 and 65535')
    catalog = _load_sample(args.sample)['catalog'] if args.sample else None
    application = build_application(args.source, args.reader, source_enabled=not args.offline, sample_catalog=catalog)
    run_server(application, args.port)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
