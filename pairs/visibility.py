from dataclasses import dataclass

from drafts.catalog import Specimen
from drafts.grid import CellKind, GridPosition
from pairs.alignment import require_aligned_pair


@dataclass(frozen=True, slots=True)
class VisibleCell:
    position: GridPosition
    state: str
    specimen: Specimen | None = None
    source_id: str | None = None


def _supplied_cell(edition, cell, state):
    return VisibleCell(cell.position, state, edition.specimens[cell.specimen_id], edition.edition_id)


def _resolve_aligned_cell(base, overlay, position):
    upper = overlay.coverage.cell_at(position)
    if upper.kind == CellKind.SPECIMEN:
        return _supplied_cell(overlay, upper, 'overlay-specimen')
    if upper.kind == CellKind.OPAQUE:
        return VisibleCell(position, 'blocked')
    lower = base.coverage.cell_at(position)
    if lower.kind == CellKind.SPECIMEN:
        return _supplied_cell(base, lower, 'base-specimen')
    return VisibleCell(position, 'open-empty')


def resolve_cell(base, overlay, position):
    require_aligned_pair(base, overlay)
    return _resolve_aligned_cell(base, overlay, position)


def resolve_grid(base, overlay):
    frame = require_aligned_pair(base, overlay)
    return tuple(_resolve_aligned_cell(base, overlay, position) for position in frame.positions())
