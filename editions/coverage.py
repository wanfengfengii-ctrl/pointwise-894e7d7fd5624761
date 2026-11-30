from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from drafts.grid import CellKind, GridCell, GridFrame, GridPosition, validate_grid


@dataclass(frozen=True, slots=True)
class EditionCoverage:
    frame: GridFrame
    layer: str
    cells: Mapping[GridPosition, GridCell]

    @property
    def default_kind(self):
        return CellKind.TRANSPARENT if self.layer == 'overlay' else CellKind.OPAQUE

    def cell_at(self, position):
        self.frame.require_position(position)
        cell = self.cells.get(position)
        if cell is not None:
            return cell
        return GridCell(position, self.default_kind)


def freeze_coverage(frame, layer, cells):
    ordered = validate_grid(frame, layer, cells)
    default_kind = CellKind.TRANSPARENT if layer == 'overlay' else CellKind.OPAQUE
    stored = {cell.position: cell for cell in ordered if cell.kind != default_kind}
    return EditionCoverage(frame, layer, MappingProxyType(stored))


def coverage_data(coverage):
    marks = []
    blocks = []
    for position in sorted(coverage.cells):
        cell = coverage.cells[position]
        if cell.kind == CellKind.SPECIMEN:
            marks.append([position.row, position.column, cell.specimen_id])
        elif cell.kind == CellKind.OPAQUE:
            blocks.append([position.row, position.column])
    return {'marks': marks, 'blocks': blocks}


def decode_coverage(frame, layer, data):
    if not isinstance(data, dict) or data.keys() != {'marks', 'blocks'}:
        raise ValueError('invalid_coverage')
    if not all(isinstance(data[key], list) for key in ('marks', 'blocks')):
        raise ValueError('invalid_coverage')
    if layer == 'base' and data['blocks']:
        raise ValueError('invalid_base_coverage')
    if len(data['marks']) + len(data['blocks']) > frame.rows * frame.columns:
        raise ValueError('invalid_coverage_size')
    cells = []
    for mark in data['marks']:
        if not isinstance(mark, list) or len(mark) != 3:
            raise ValueError('invalid_mark')
        row, column, specimen_id = mark
        cells.append(GridCell(GridPosition(row, column), CellKind.SPECIMEN, specimen_id))
    for block in data['blocks']:
        if not isinstance(block, list) or len(block) != 2:
            raise ValueError('invalid_block')
        cells.append(GridCell(GridPosition(*block), CellKind.OPAQUE))
    return freeze_coverage(frame, layer, cells)
