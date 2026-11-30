from dataclasses import dataclass
from html import escape

from drafts.grid import GridPosition, parse_coordinate, require_identifier


@dataclass(frozen=True, slots=True)
class SelectionTarget:
    pair_id: str
    position: GridPosition


def parse_selection_target(fields):
    if not {'pair_id', 'row', 'column'} <= fields.keys():
        raise ValueError('missing_selection_field')
    pair_id = require_identifier(fields['pair_id'])
    position = GridPosition(parse_coordinate(fields['row']), parse_coordinate(fields['column']))
    return SelectionTarget(pair_id, position)


def render_target_fields(target):
    position = target.position
    return (
        f'<input type="hidden" name="pair_id" value="{escape(target.pair_id)}">'
        f'<input type="hidden" name="row" value="{position.row}">'
        f'<input type="hidden" name="column" value="{position.column}">'
    )


def render_confirm_form(target):
    return ('<form method="post" action="/confirm" data-channel="confirm">'
            f'{render_target_fields(target)}<button type="submit">正式领件</button></form>')
