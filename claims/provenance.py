from dataclasses import dataclass

from drafts.grid import GridPosition
from pairs.records import FixedPair
from pairs.visibility import VisibleCell


@dataclass(frozen=True, slots=True)
class ClaimProvenance:
    pair_id: str
    position: GridPosition
    specimen_id: str
    base_id: str
    overlay_id: str
    source_id: str


def build_provenance(pair: FixedPair, visible: VisibleCell):
    if visible.specimen is None:
        raise ValueError('cell_not_selectable')
    if visible.source_id not in (pair.base_id, pair.overlay_id):
        raise ValueError('invalid_supplier')
    return ClaimProvenance(
        pair.pair_id, visible.position, visible.specimen.id, pair.base_id, pair.overlay_id, visible.source_id
    )
