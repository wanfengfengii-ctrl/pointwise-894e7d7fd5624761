import json

from tests import DAY, NEW, HTTPTest, ReaderMarkup, target


def forms_at(markup, row, column):
    return [form for form in markup.forms if (form['fields']['row'], form['fields']['column'])
            == (str(row), str(column))]


class TestReader(HTTPTest):
    def test_offline_source(self):
        base_id, overlay_id, pair_id = self.workday()
        self.api('POST', '/source/stop')
        self.assertEqual(self.api('POST', '/issue', {'revision_id': 'R-test'}, status=503), {'error': 'source_offline'})
        page = ReaderMarkup(self.page(pair_id))
        expected = [[1, 1, 'base-specimen'], [1, 2, 'blocked'], [1, 3, 'overlay-specimen'],
                    [2, 1, 'open-empty'], [2, 2, 'base-specimen'], [2, 3, 'open-empty']]
        self.assertEqual(page.cells, expected)
        self.assertEqual(forms_at(page, 1, 2), [])
        self.assertEqual(forms_at(page, 2, 1), [])
        downstream = []
        for column, specimen_id, source_id in ((1, 'S', base_id), (3, 'K', overlay_id)):
            forms = forms_at(page, 1, column)
            self.assertEqual([form['channel'] for form in forms], ['pointer', 'keyboard'])
            preview = self.submit(forms[0])
            self.assertIn(f'data-specimen="{specimen_id}" data-source="{source_id}"', preview)
            receipt = self.submit(ReaderMarkup(preview).forms[0], status=201, want_json=True)
            downstream.append([receipt['specimen_id'], receipt['base_id'], receipt['overlay_id'], receipt['source_id']])
        blocked = self.api('POST', '/confirm', target(pair_id, 1, 2), status=422)
        self.assertEqual(blocked, {'error': 'cell_not_selectable'})
        expected_downstream = [['S', base_id, overlay_id, base_id], ['K', base_id, overlay_id, overlay_id]]
        self.assertEqual(downstream, expected_downstream)
        self.assertEqual(self.counts(self.reader, 'claim_receipts'), (2,))
        print('POINTWISE_SCENARIO ' + json.dumps({
            'case_id': 'v5', 'input': {'drafts': DAY['drafts'], 'source_enabled': False},
            'expected': expected, 'actual': page.cells,
            'downstream_expected': {'receipts': expected_downstream, 'blocked': {'error': 'cell_not_selectable'}},
            'downstream_actual': {'receipts': downstream, 'blocked': blocked},
            'code_paths': ['editions/coverage.py', 'pairs/visibility.py', 'reader/page.py', 'claims/acceptance.py'],
            'oracle': '手算六格。观察片仅遮第一行第二格并提供第一行第三格，其余取同格底图。两份实收原号由发行响应代入。',
        }, ensure_ascii=False, separators=(',', ':')))

    def test_opaque_no_fallback(self):
        base_id, overlay_id, covered = self.workday()
        transparent = dict(DAY['drafts']['overlay'], cells=DAY['drafts']['overlay']['cells'].replace('1,2,opaque', '1,2,transparent'))
        open_overlay = self.received_draft(transparent)
        uncovered = self.pair(base_id, open_overlay)
        self.api('POST', '/source/stop')
        covered_page = ReaderMarkup(self.page(covered))
        uncovered_page = ReaderMarkup(self.page(uncovered))
        self.assertEqual(forms_at(covered_page, 1, 2), [])
        self.assertEqual([form['channel'] for form in forms_at(uncovered_page, 1, 2)], ['pointer', 'keyboard'])
        rejected = self.request('POST', '/select', target(covered, 1, 2), status=422)
        self.assertIn(f'data-pair="{covered}"', rejected)
        self.assertIn('这一格没有可选标本', rejected)
        self.assertNotIn('data-channel="confirm"', rejected)
        accepted = self.request('POST', '/select', target(uncovered, 1, 2))
        self.assertIn(f'data-specimen="S" data-source="{base_id}"', accepted)
        single = self.request('GET', '/single', {'edition_id': overlay_id})
        self.assertEqual(ReaderMarkup(single).cells[:3], [[1, 1, 'transparent'], [1, 2, 'opaque'], [1, 3, 'specimen']])

    def test_unknown_pair(self):
        response = self.request('GET', '/view', {'pair_id': 'P-unknown'}, status=404)
        self.assertIn('pair_not_found', response)
        self.assertEqual(ReaderMarkup(response).forms, [])

    def test_selection_channels(self):
        base_id, _, pair_id = self.workday()
        pointer, keyboard = forms_at(ReaderMarkup(self.page(pair_id)), 1, 1)
        self.assertEqual((pointer['channel'], keyboard['channel']), ('pointer', 'keyboard'))
        self.assertEqual((pointer['tabindex'], keyboard['tabindex']), ('-1', None))
        for form in (pointer, keyboard):
            self.assertEqual(form['fields'], target(pair_id, 1, 1))
            preview = self.submit(form)
            self.assertIn(f'data-specimen="S" data-source="{base_id}"', preview)
            confirm, = ReaderMarkup(preview).forms
            self.assertEqual((confirm['action'], confirm['fields']), ('/confirm', target(pair_id, 1, 1)))

    def test_multi_cell_keyboard(self):
        base_id, _, _ = self.workday()
        observation = self.received_draft(dict(DAY['drafts']['overlay'], cells='1,3,opaque'))
        pair_id = self.pair(base_id, observation)
        page = ReaderMarkup(self.page(pair_id))
        for column in (1, 2):
            with self.subTest(column=column):
                controls = forms_at(page, 1, column)
                self.assertEqual([form['channel'] for form in controls], ['pointer', 'keyboard'])
                for control in controls:
                    preview = self.submit(control)
                    self.assertIn(f'data-specimen="S" data-source="{base_id}"', preview)
                    confirm, = ReaderMarkup(preview).forms
                    self.assertEqual(confirm['fields'], target(pair_id, 1, column))

    def test_fixed_page_context(self):
        base_id, _, old_pair = self.workday()
        old_forms = forms_at(ReaderMarkup(self.page(old_pair)), 1, 1)
        old_confirm, = ReaderMarkup(self.submit(old_forms[0])).forms
        new_id = self.received_draft(NEW['overlay'])
        new_pair = self.pair(base_id, new_id)
        new_page = ReaderMarkup(self.page(new_pair))
        self.assertNotIn('confirm', [form['channel'] for form in new_page.forms])
        for old_form in old_forms:
            old_preview = self.submit(old_form)
            self.assertIn(f'data-specimen="S" data-source="{base_id}"', old_preview)
            self.assertEqual(ReaderMarkup(old_preview).forms[0]['fields'], target(old_pair, 1, 1))
        newer = self.submit(forms_at(new_page, 1, 1)[1])
        self.assertIn(f'data-specimen="M" data-source="{new_id}"', newer)
        issued = self.submit(old_confirm, status=201, want_json=True)
        self.assertEqual((issued['pair_id'], issued['source_id']), (old_pair, base_id))
