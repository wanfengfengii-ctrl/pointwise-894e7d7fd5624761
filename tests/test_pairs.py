from tests import DAY, HTTPTest


class TestPair(HTTPTest):
    def test_different_frames(self):
        base_id = self.received_draft(DAY['drafts']['base'])
        overlay_id = self.received_draft(dict(DAY['drafts']['overlay'], frame_id='strip'))
        answer = self.api('POST', '/pair', {'base_id': base_id, 'overlay_id': overlay_id}, status=422)
        self.assertEqual(answer, {'error': 'different_frame_identity'})
        self.assertEqual(self.counts(self.reader, 'fixed_pairs'), (0,))

    def test_frame_identity(self):
        base_id = self.received_draft(DAY['drafts']['base'])
        study = self.received_draft(dict(DAY['drafts']['overlay'], frame_id='study'))
        result = self.api('POST', '/pair', {'base_id': base_id, 'overlay_id': study}, status=422)
        self.assertEqual(result, {'error': 'different_frame_identity'})
        self.assertEqual(self.counts(self.reader, 'fixed_pairs'), (0,))
        aligned = self.received_draft(DAY['drafts']['overlay'])
        pair_id = self.pair(base_id, aligned)
        self.assertIn(pair_id, self.page(pair_id))

    def test_same_frame_name_with_changed_dimensions(self):
        base_id = self.received_draft(DAY['drafts']['base'])
        self.sql(self.source, 'UPDATE catalog_frames SET rows = 3 WHERE id = ?', ('hall',))
        overlay_id = self.received_draft(DAY['drafts']['overlay'])
        result = self.api('POST', '/pair', {'base_id': base_id, 'overlay_id': overlay_id}, status=422)
        self.assertEqual(result, {'error': 'different_frame_dimensions'})
        self.assertEqual(self.counts(self.reader, 'fixed_pairs'), (0,))

    def test_order_and_intake(self):
        base_id = self.received_draft(DAY['drafts']['base'])
        overlay = self.issue(self.save(DAY['drafts']['overlay']))
        overlay_id = overlay['edition_id']
        ahead = self.api('POST', '/pair', {'base_id': base_id, 'overlay_id': overlay_id}, status=422)
        self.assertEqual(ahead, {'error': 'pair_requires_received_editions'})
        self.receive(overlay)
        reversed_pair = self.api('POST', '/pair', {'base_id': overlay_id, 'overlay_id': base_id}, status=422)
        self.assertEqual(reversed_pair, {'error': 'invalid_layer_order'})
        self.assertEqual(self.counts(self.reader, 'fixed_pairs'), (0,))
        self.pair(base_id, overlay_id)
        self.assertEqual(self.counts(self.reader, 'fixed_pairs'), (1,))
