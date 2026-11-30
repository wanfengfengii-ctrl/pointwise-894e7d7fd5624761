from tests import HTTPTest, ReaderMarkup, target


class TestClaim(HTTPTest):
    def test_occluded_cell(self):
        base_id, overlay_id, pair_id = self.workday()
        self.api('POST', '/source/stop')
        page = ReaderMarkup(self.page(pair_id))
        first_row = [form for form in page.forms if form['fields']['row'] == '1']
        self.assertEqual([(form['channel'], form['fields']['column']) for form in first_row],
                         [('pointer', '1'), ('pointer', '3'), ('keyboard', '1'), ('keyboard', '3')])
        preview = self.submit(first_row[0])
        confirmation, = ReaderMarkup(preview).forms
        answer = self.submit(confirmation, status=201, want_json=True)
        self.assertEqual({key: value for key, value in answer.items() if key != 'receipt_id'},
                         {'pair_id': pair_id, 'row': 1, 'column': 1, 'specimen_id': 'S',
                          'base_id': base_id, 'overlay_id': overlay_id, 'source_id': base_id})
        changed_cell = dict(confirmation['fields'], column='2')
        self.assertEqual(self.api('POST', confirmation['action'], changed_cell, status=422),
                         {'error': 'cell_not_selectable'})
        self.assertEqual(self.counts(self.reader, 'claim_receipts'), (1,))

    def test_upper_specimen(self):
        base_id, overlay_id, pair_id = self.workday()
        answer = self.api('POST', '/confirm', target(pair_id, 1, 3), status=201)
        self.assertEqual((answer['specimen_id'], answer['base_id'], answer['overlay_id'], answer['source_id']),
                         ('K', base_id, overlay_id, overlay_id))

    def test_no_write(self):
        _, _, pair_id = self.workday()
        for row, column, error in ((1, 2, 'cell_not_selectable'), (2, 1, 'cell_not_selectable'),
                                   (1, 4, 'outside_grid'), (0, 1, 'invalid_coordinate')):
            with self.subTest(row=row, column=column):
                self.assertEqual(self.api('POST', '/confirm', target(pair_id, row, column), status=422),
                                 {'error': error})
        missing = self.api('POST', '/confirm', target('P-missing', 1, 1), status=404)
        self.assertEqual(missing, {'error': 'pair_not_found'})
        self.assertEqual(self.counts(self.reader, 'claim_receipts'), (0,))
