from dataclasses import dataclass

from drafts.grid import GridFrame
from editions.intake import get_received_edition
from pairs.records import FixedPair
from pairs.visibility import VisibleCell, resolve_cell, resolve_grid


@dataclass(frozen=True, slots=True)
class PairView:
    pair: FixedPair
    frame: GridFrame
    cells: tuple[VisibleCell, ...]


def load_received_pair(received, base_id, overlay_id):
    return get_received_edition(received, base_id), get_received_edition(received, overlay_id)


def _fixed_material(received, pairs, pair_id):
    pair = pairs.get(pair_id)
    base, overlay = load_received_pair(received, pair.base_id, pair.overlay_id)
    return pair, base, overlay


def lookup_pair_view(received, pairs, pair_id):
    pair, base, overlay = _fixed_material(received, pairs, pair_id)
    return PairView(pair, base.frame, resolve_grid(base, overlay))


def lookup_visible_cell(received, pairs, pair_id, position):
    pair, base, overlay = _fixed_material(received, pairs, pair_id)
    return pair, resolve_cell(base, overlay, position)
