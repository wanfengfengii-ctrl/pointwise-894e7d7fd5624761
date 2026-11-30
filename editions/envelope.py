import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType

from drafts.catalog import Specimen
from drafts.grid import GridFrame, require_identifier
from editions.coverage import EditionCoverage, coverage_data, decode_coverage


@dataclass(frozen=True, slots=True)
class EditionEnvelope:
    edition_id: str
    revision_id: str
    coverage: EditionCoverage
    specimens: Mapping[str, Specimen]

    @property
    def layer(self):
        return self.coverage.layer

    @property
    def frame(self):
        return self.coverage.frame


def _canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(body):
    return sha256(_canonical(body).encode('utf-8')).hexdigest()


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_json_key')
        result[key] = value
    return result


def encode_edition(edition):
    body = {
        'edition_id': edition.edition_id,
        'revision_id': edition.revision_id,
        'layer': edition.layer,
        'frame': {'id': edition.frame.id, 'rows': edition.frame.rows, 'columns': edition.frame.columns},
        'coverage': coverage_data(edition.coverage),
        'specimens': [{'id': specimen.id, 'name': specimen.name} for _, specimen in sorted(edition.specimens.items())],
    }
    return _canonical({'version': 1, 'body': body, 'sha256': _digest(body)})


def decode_edition(bundle):
    try:
        return _decode(bundle)
    except (TypeError, ValueError, KeyError, RecursionError, OverflowError) as exc:
        raise ValueError('invalid_edition') from exc


def _decode(bundle):
    wrapper = json.loads(bundle, object_pairs_hook=_unique_keys)
    if not isinstance(wrapper, dict) or wrapper.keys() != {'version', 'body', 'sha256'}:
        raise ValueError('invalid_wrapper')
    if type(wrapper['version']) is not int or wrapper['version'] != 1:
        raise ValueError('unsupported_edition_version')
    body = wrapper['body']
    if not isinstance(body, dict) or body.keys() != {
        'edition_id', 'revision_id', 'layer', 'frame', 'coverage', 'specimens'
    }:
        raise ValueError('invalid_body')
    if wrapper['sha256'] != _digest(body):
        raise ValueError('invalid_digest')
    edition_id = require_identifier(body['edition_id'])
    revision_id = require_identifier(body['revision_id'])
    frame = GridFrame(**body['frame'])
    coverage = decode_coverage(frame, body['layer'], body['coverage'])
    if not isinstance(body['specimens'], list):
        raise ValueError('invalid_specimens')
    specimens = {}
    for entry in body['specimens']:
        specimen = Specimen(**entry)
        if specimen.id in specimens:
            raise ValueError('duplicated_specimen')
        specimens[specimen.id] = specimen
    used = {cell.specimen_id for cell in coverage.cells.values() if cell.specimen_id is not None}
    if specimens.keys() != used:
        raise ValueError('invalid_specimen_references')
    return EditionEnvelope(edition_id, revision_id, coverage, MappingProxyType(specimens))
