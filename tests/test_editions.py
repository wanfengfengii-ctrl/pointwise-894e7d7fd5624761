from editions.envelope import decode_edition
from drafts.grid import GridPosition
from tests import DAY, HTTPTest


class TestEdition(HTTPTest):
    def test_independent_issue(self):
        base_revision = self.save(DAY['drafts']['base'])
        overlay_revision = self.save(DAY['drafts']['overlay'])
        base = self.issue(base_revision)
        overlay = self.issue(overlay_revision)
        self.assertNotEqual(base['edition_id'], overlay['edition_id'])
        self.assertEqual(decode_edition(base['bundle']).revision_id, base_revision)
        self.assertEqual(decode_edition(overlay['bundle']).revision_id, overlay_revision)
        self.assertEqual(self.counts(self.reader, 'fixed_pairs'), (0,))
        self.receive(overlay)
        self.receive(base)
        self.receive(overlay)
        self.assertEqual(self.counts(self.reader, 'received_editions'), (2,))
        self.assertEqual(self.api('GET', '/issued', {'edition_id': base['edition_id']}), base)

    def test_requested_revision(self):
        first = self.save(DAY['drafts']['base'])
        latest = self.save(dict(DAY['drafts']['base'], cells='1,1,specimen,M'))
        self.assertNotEqual(first, latest)
        issued = self.issue(first)
        edition_id = self.receive(issued)
        stored = self.sql(self.reader, 'SELECT bundle FROM received_editions WHERE edition_id = ?', (edition_id,))
        edition = decode_edition(stored[0][0])
        self.assertEqual((edition.revision_id, edition.coverage.cell_at(GridPosition(1, 1)).specimen_id),
                         (first, 'S'))

    def test_missing_revision(self):
        answer = self.api('POST', '/issue', {'revision_id': 'R-missing'}, status=404)
        self.assertEqual(answer, {'error': 'revision_not_found'})
        self.assertEqual(self.counts(self.source, 'issued_editions'), (0,))

    def test_frozen_coverage(self):
        revision = self.save(DAY['drafts']['overlay'])
        edition_id = self.receive(self.issue(revision))
        rows = self.sql(self.reader, 'SELECT bundle FROM received_editions WHERE edition_id = ?', (edition_id,))
        edition = decode_edition(rows[0][0])
        cells = [edition.coverage.cell_at(GridPosition(1, column)) for column in (1, 2, 3)]
        self.assertEqual([(cell.kind.value, cell.specimen_id) for cell in cells],
                         [('transparent', None), ('opaque', None), ('specimen', 'K')])
        self.assertEqual((edition.edition_id, edition.revision_id), (edition_id, revision))

    def test_repeat_initialization(self):
        revision = self.save(DAY['drafts']['base'])
        self.sql(self.source, 'UPDATE catalog_specimens SET name = ? WHERE id = ?', ('馆员手改名', 'S'))
        self.sql(self.source, 'DELETE FROM catalog_specimens WHERE id = ?', ('K',))
        self.sql(self.source, 'DELETE FROM catalog_frames WHERE id = ?', ('strip',))
        self.restart()
        self.assertEqual(self.sql(self.source, 'SELECT id, name FROM catalog_specimens ORDER BY id'),
                         [('M', '石英'), ('S', '馆员手改名')])
        self.assertEqual(self.sql(self.source, 'SELECT id FROM catalog_frames ORDER BY id'), [('hall',), ('study',)])
        self.assertEqual(self.counts(self.source, 'catalog_imports', 'draft_revisions'), (1, 1))
        existing = decode_edition(self.issue(revision)['bundle'])
        current = decode_edition(self.issue(self.save(DAY['drafts']['base']))['bundle'])
        self.assertEqual(existing.specimens['S'].name, '银杏叶')
        self.assertEqual(current.specimens['S'].name, '馆员手改名')
