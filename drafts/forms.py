from html import escape

from drafts.grid import CellKind, GridCell, GridPosition, parse_coordinate
from drafts.revisions import save_revision


def render_draft_form(catalog, values=None, error=None):
    values = values or {}
    frames = []
    for frame in catalog.list_frames():
        selected = ' selected' if values.get('frame_id') == frame.id else ''
        frames.append(f'<option value="{escape(frame.id)}"{selected}>'
                      f'{escape(frame.id)} · {frame.rows} × {frame.columns}</option>')
    layers = []
    for layer, title in (('base', '底图'), ('overlay', '观察片')):
        selected = ' selected' if values.get('layer') == layer else ''
        layers.append(f'<option value="{layer}"{selected}>{title}</option>')
    specimens = ''.join(
        f'<li><code>{escape(item.id)}</code> {escape(item.name)}</li>' for item in catalog.list_specimens()
    )
    notice = f'<p role="alert">保存失败：{escape(error)}</p>' if error else ''
    return (
        f'{notice}<form method="post" action="/save">'
        f'<label>图框 <select name="frame_id" required>{"".join(frames)}</select></label>'
        f'<label>图件 <select name="layer">{"".join(layers)}</select></label>'
        '<p>每行输入 行,列,格况[,标本号]。格况为 specimen、opaque 或 transparent。</p>'
        f'<label>格子<textarea name="cells" rows="9">{escape(values.get("cells", ""))}</textarea></label>'
        '<button type="submit">保存修订</button></form>'
        f'<h2>标本登记册</h2><ul>{specimens}</ul>'
    )


def parse_draft_form(fields):
    if not {'frame_id', 'layer', 'cells'} <= fields.keys():
        raise ValueError('missing_draft_field')
    cells = []
    for line in fields['cells'].splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split(',')]
        if len(parts) not in (3, 4):
            raise ValueError('invalid_cell_line')
        row, column, kind = parts[:3]
        try:
            cell_kind = CellKind(kind)
        except ValueError as exc:
            raise ValueError('invalid_cell_kind') from exc
        position = GridPosition(parse_coordinate(row), parse_coordinate(column))
        specimen_id = parts[3] if len(parts) == 4 else None
        cells.append(GridCell(position, cell_kind, specimen_id))
    return fields['frame_id'].strip(), fields['layer'].strip(), cells


def handle_save(catalog, store, fields):
    return save_revision(catalog, store, *parse_draft_form(fields))
