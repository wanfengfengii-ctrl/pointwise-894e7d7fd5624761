import hashlib
import json

from tests import DAY, HTTPTest, ReaderMarkup


def reseal(wrapper):
    body = json.dumps(wrapper['body'], ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    wrapper['sha256'] = hashlib.sha256(body.encode('utf-8')).hexdigest()
    return json.dumps(wrapper, ensure_ascii=False)


class TestIntake(HTTPTest):
    def test_damaged_edition(self):
        base_id = self.received_draft(DAY['drafts']['base'])
        overlay = self.issue(self.save(DAY['drafts']['overlay']))
        damaged = json.loads(overlay['bundle'])
        damaged['body']['coverage']['blocks'].clear()
        result = self.api('POST', '/intake', {'bundle': json.dumps(damaged)}, status=422)
        self.assertEqual(result, {'error': 'invalid_edition'})
        self.assertEqual(self.counts(self.reader, 'received_editions'), (1,))
        page = self.request('GET', '/single', {'edition_id': base_id})
        self.assertEqual(ReaderMarkup(page).cells[0], [1, 1, 'specimen'])
        self.receive(overlay)

    def test_damaged_replay(self):
        issue = self.issue(self.save(DAY['drafts']['overlay']))
        edition_id = self.receive(issue)
        issue_body = json.loads(issue['bundle'])
        issue_body['body']['coverage']['blocks'].clear()
        broken = self.api('POST', '/intake', {'bundle': json.dumps(issue_body)}, status=422)
        self.assertEqual(broken, {'error': 'invalid_edition'})
        conflicting = self.api('POST', '/intake', {'bundle': reseal(issue_body)}, status=422)
        self.assertEqual(conflicting, {'error': 'edition_conflict'})
        self.receive(issue)
        edition = self.sql(self.reader, 'SELECT edition_id, bundle FROM received_editions')
        self.assertEqual(edition, [(edition_id, issue['bundle'])])

    def test_resealed_invalid_coverage(self):
        issue = self.issue(self.save(DAY['drafts']['overlay']))
        for coverage in ({'marks': [[1, 3, 'K']], 'blocks': [[1, 3]]},
                         {'marks': [[1, 3, 'K']], 'blocks': [[True, 2]]},
                         {'marks': [[1, 3, 'unknown']], 'blocks': []}):
            with self.subTest(coverage=coverage):
                wrapper = json.loads(issue['bundle'])
                wrapper['body']['coverage'] = coverage
                result = self.api('POST', '/intake', {'bundle': reseal(wrapper)}, status=422)
                self.assertEqual(result, {'error': 'invalid_edition'})
        self.assertEqual(self.counts(self.reader, 'received_editions'), (0,))
