from tests import NEW, HTTPTest, ReaderMarkup, target


class TestHistory(HTTPTest):
    def test_reopen_after_reissue(self):
        base_id, old_overlay, old_pair = self.workday()
        old_view = self.page(old_pair)
        old_control = ReaderMarkup(old_view).forms[0]
        old_form, = ReaderMarkup(self.submit(old_control)).forms
        original = self.submit(old_form, status=201, want_json=True)
        newer_overlay = self.received_draft(NEW['overlay'])
        self.assertNotEqual(old_overlay, newer_overlay)
        new_pair = self.pair(base_id, newer_overlay)
        self.stop_server()
        self.source.rename(self.source.with_suffix('.offline'))
        self.start_server(offline=True)
        self.assertFalse(self.source.exists())
        self.request('GET', '/drafts/new', status=503)
        self.assertEqual(self.page(old_pair), old_view)
        new_view = ReaderMarkup(self.page(new_pair))
        self.assertEqual(new_view.cells[:3], [[1, 1, 'overlay-specimen'], [1, 2, 'base-specimen'], [1, 3, 'overlay-specimen']])
        new_form, = ReaderMarkup(self.submit(new_view.forms[0])).forms
        new_receipt = self.submit(new_form, status=201, want_json=True)
        replay = self.submit(old_form, status=201, want_json=True)
        self.assertEqual((new_receipt['specimen_id'], new_receipt['source_id']), ('M', newer_overlay))
        self.assertEqual((replay['specimen_id'], replay['source_id'], replay['overlay_id']), ('S', base_id, old_overlay))
        self.assertEqual(self.api('GET', '/receipt', {'receipt_id': original['receipt_id']}), original)
        self.assertEqual(self.api('POST', '/confirm', target(old_pair, 1, 2), status=422),
                         {'error': 'cell_not_selectable'})
        self.assertEqual(self.counts(self.reader, 'claim_receipts'), (3,))

    def test_read_snapshot(self):
        base_id, overlay_id, pair_id = self.workday()
        receipt = self.api('POST', '/confirm', target(pair_id, 1, 3), status=201)
        self.assertEqual(receipt['source_id'], overlay_id)
        self.pair(base_id, self.received_draft(dict(NEW['overlay'], cells='1,3,specimen,M')))
        self.restart(offline=True)
        original = self.api('GET', '/receipt', {'receipt_id': receipt['receipt_id']})
        self.assertEqual(original, receipt)
        self.assertEqual((original['row'], original['column'], original['specimen_id']), (1, 3, 'K'))
        self.assertEqual(self.counts(self.reader, 'claim_receipts'), (1,))

    def test_unknown_receipt(self):
        data = self.api('GET', '/receipt', {'receipt_id': 'C-unknown'}, status=404)
        self.assertEqual(data, {'error': 'receipt_not_found'})
        self.assertEqual(self.counts(self.reader, 'claim_receipts'), (0,))
