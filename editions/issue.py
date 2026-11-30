from types import MappingProxyType
from uuid import uuid4

from drafts.revisions import get_revision
from editions.coverage import freeze_coverage
from editions.envelope import EditionEnvelope, encode_edition


def issue_edition(revisions, issued, revision_id):
    revision = get_revision(revisions, revision_id)
    coverage = freeze_coverage(revision.frame, revision.layer, revision.cells)
    specimens = MappingProxyType({specimen.id: specimen for specimen in revision.specimens})
    edition = EditionEnvelope(f'E-{uuid4().hex}', revision.revision_id, coverage, specimens)
    bundle = encode_edition(edition)
    issued.insert_issued(edition.edition_id, bundle)
    return edition, bundle


def get_issued_edition(issued, edition_id):
    return issued.get_issued(edition_id)
