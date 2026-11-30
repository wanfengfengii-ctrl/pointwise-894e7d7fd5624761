from dataclasses import dataclass
from enum import StrEnum
from re import fullmatch


class CellKind(StrEnum):
    TRANSPARENT = 'transparent'
    OPAQUE = 'opaque'
    SPECIMEN = 'specimen'


def require_identifier(value):
    if not isinstance(value, str) or not fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value):
        raise ValueError('invalid_identifier')
    return value


def parse_coordinate(value):
    if not isinstance(value, str) or not fullmatch(r'[0-9]{1,9}', value):
        raise ValueError('invalid_coordinate')
    return int(value)


@dataclass(frozen=True, order=True, slots=True)
class GridPosition:
    row: int
    column: int

    def __post_init__(self):
        if any(type(value) is not int or value < 1 for value in (self.row, self.column)):
            raise ValueError('invalid_coordinate')


@dataclass(frozen=True, slots=True)
class GridFrame:
    id: str
    rows: int
    columns: int

    def __post_init__(self):
        require_identifier(self.id)
        if any(type(side) is not int or not 1 <= side <= 40 for side in (self.rows, self.columns)):
            raise ValueError('invalid_frame_size')

    def require_position(self, position):
        if not isinstance(position, GridPosition) or position.row > self.rows or position.column > self.columns:
            raise ValueError('outside_grid')

    def positions(self):
        for row in range(1, self.rows + 1):
            for column in range(1, self.columns + 1):
                yield GridPosition(row, column)


@dataclass(frozen=True, slots=True)
class GridCell:
    position: GridPosition
    kind: CellKind
    specimen_id: str | None = None


def validate_grid(frame, layer, cells):
    if layer not in ('base', 'overlay'):
        raise ValueError('invalid_layer')
    by_position = {}
    for cell in cells:
        frame.require_position(cell.position)
        if cell.position in by_position:
            raise ValueError('duplicate_position')
        if not isinstance(cell.kind, CellKind):
            raise ValueError('invalid_cell_kind')
        if layer == 'base' and cell.kind == CellKind.TRANSPARENT:
            raise ValueError('transparent_base_cell')
        if cell.kind == CellKind.SPECIMEN:
            require_identifier(cell.specimen_id)
        elif cell.specimen_id is not None:
            raise ValueError('specimen_on_blank_cell')
        by_position[cell.position] = cell
    return tuple(by_position[position] for position in sorted(by_position))
