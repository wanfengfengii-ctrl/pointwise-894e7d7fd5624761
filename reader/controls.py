from html import escape

from reader.forms import SelectionTarget, render_target_fields


def _select_form(pair_id, cell, channel):
    target = SelectionTarget(pair_id, cell.position)
    row, column = cell.position.row, cell.position.column
    name = escape(cell.specimen.name)
    position_label = f'第 {row} 行第 {column} 列'
    if channel == 'pointer':
        button = (f'<button type="submit" tabindex="-1" aria-label="{position_label}，{name}">'
                  f'{name}</button>')
    else:
        button = f'<button type="submit">{position_label} · {name}</button>'
    return (f'<form method="post" action="/select" data-channel="{channel}">'
            f'{render_target_fields(target)}{button}</form>')


def render_pointer_controls(pair_id, cell):
    if cell.specimen is None:
        return ''
    return _select_form(pair_id, cell, 'pointer')


def render_keyboard_controls(pair_id, cells):
    items = [f'<li>{_select_form(pair_id, cell, "keyboard")}</li>' for cell in cells if cell.specimen is not None]
    if not items:
        return '<p>本页没有可选标本。</p>'
    return f'<ol class="keyboard">{"".join(items)}</ol>'
