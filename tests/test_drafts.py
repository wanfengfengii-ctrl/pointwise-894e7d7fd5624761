from drafts.grid import GridPosition
from editions.envelope import decode_edition
from tests import DAY, HTTPTest


class TestDraft(HTTPTest):
    def test_outside_grid(self):
        original = self.save(DAY['drafts']['base'])
        invalid = dict(DAY['drafts']['base'], cells='1,1,specimen,M\n3,1,specimen,S')
        page = self.request('POST', '/save', invalid, status=422)
        self.assertIn('outside_grid', page)
        self.assertIn('3,1,specimen,S', page)
        edition = decode_edition(self.issue(original)['bundle'])
        self.assertEqual(edition.revision_id, original)
        self.assertEqual(edition.coverage.cell_at(GridPosition(1, 1)).specimen_id, 'S')

    def test_atomic_save(self):
        self.save(DAY['drafts']['base'])
        tables = ('draft_revisions', 'draft_cells', 'draft_specimens')
        before = self.counts(self.source, *tables)
        invalid = dict(DAY['drafts']['base'], cells='1,1,specimen,M\n1,4,specimen,S')
        self.assertEqual(self.api('POST', '/save', invalid, status=422), {'error': 'outside_grid'})
        self.assertEqual(self.counts(self.source, *tables), before)

    def test_unknown_specimen(self):
        draft = dict(DAY['drafts']['overlay'], cells='1,1,opaque\n1,2,specimen,unknown')
        result = self.api('POST', '/save', draft, status=422)
        self.assertEqual(result, {'error': 'unknown_specimen'})
        self.assertEqual(self.counts(self.source, 'draft_revisions', 'draft_cells', 'draft_specimens'), (0, 0, 0))

    def test_duplicate_and_invalid_kind(self):
        for cells, error in (('1,1,specimen,S\n1,1,opaque', 'duplicate_position'),
                             ('1,1,transparent', 'transparent_base_cell'),
                             ('1,1,opaque,S', 'specimen_on_blank_cell'),
                             ('1.0,1,specimen,S', 'invalid_coordinate')):
            with self.subTest(cells=cells):
                response = self.api('POST', '/save', dict(DAY['drafts']['base'], cells=cells), status=422)
                self.assertEqual(response, {'error': error})
        self.assertEqual(self.counts(self.source, 'draft_revisions'), (0,))
