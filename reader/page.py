from html import escape
from urllib.parse import urlencode

from drafts.grid import CellKind
from editions.intake import get_received_edition
from pairs.lookup import lookup_pair_view
from reader.controls import render_keyboard_controls, render_pointer_controls


_STYLES = '''
:root{color:#1d3229;background:#faf8f0;font:1rem/1.5 system-ui,sans-serif}
body{margin:1.25rem auto;padding:0 1rem;max-width:65rem} a{color:#175942} h1,h2{line-height:1.25}
form{margin:.75rem 0} label{display:block;margin:.4rem 0} input,select,textarea,button{font:inherit}
textarea{display:block;width:min(44rem,98%)} button{cursor:pointer} :focus-visible{outline:3px solid #a34a14}
.grid-wrap{overflow:auto;padding:.25rem}.grid{list-style:none;padding:0;margin:0;min-width:max-content;display:grid;
  grid-template-columns:repeat(var(--columns),minmax(6.25rem,1fr));gap:.35rem}
.cell{border:1px solid #6d8277;border-radius:.25rem;position:relative;min-height:4rem;padding:.25rem .4rem}
.cell small{display:block}.blocked,.opaque{background:#e1d9c9}.open-empty,.transparent{background:#fffdf7}
.base-specimen,.specimen{background:#d9e9cc}.overlay-specimen{background:#cbe4e1}
.cell form{margin:0}.cell button{position:absolute;inset:0;width:100%;border:0;background:transparent;
  color:inherit;padding:1.15rem .35rem .25rem;overflow-wrap:anywhere}.cell:has(button:hover){border-color:#17493a}
.keyboard form{margin:.35rem 0} code,dd{overflow-wrap:anywhere} [role=alert]{color:#852b16}
'''


_STATE_LABELS = {'blocked': '遮挡留白', 'open-empty': '露空'}


def document(title, body):
    safe_title = escape(title)
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{safe_title}</title><style>{_STYLES}</style><body>'
            '<nav aria-label="站点"><a href="/">实收叠图台</a></nav>'
            f'<main><h1>{safe_title}</h1>{body}</main></body></html>')


def _grid(frame, entries):
    return (f'<div class="grid-wrap"><ol class="grid" style="--columns:{frame.columns}">'
            f'{"".join(entries)}</ol></div>')


def _cell(position, state, label, contents):
    return (f'<li class="cell {state}" data-state="{state}" data-row="{position.row}" '
            f'data-column="{position.column}"><small>{position.row},{position.column}</small>'
            f'{escape(label)}{contents}</li>')


def open_reader_page(received, pairs, pair_id, notice=None):
    return render_reader_page(lookup_pair_view(received, pairs, pair_id), notice)


def render_reader_page(view, notice=None):
    pair = view.pair
    items = []
    for cell in view.cells:
        label = _STATE_LABELS[cell.state] if cell.specimen is None else ''
        items.append(_cell(cell.position, cell.state, label, render_pointer_controls(pair.pair_id, cell)))
    alert = f'<p role="alert">{escape(notice)}</p>' if notice else ''
    base_link = '/single?' + urlencode({'edition_id': pair.base_id})
    overlay_link = '/single?' + urlencode({'edition_id': pair.overlay_id})
    return document('固定叠图', (
        f'<section data-pair="{escape(pair.pair_id)}">'
        f'<p>固定对 <code>{escape(pair.pair_id)}</code> · 图框 {escape(view.frame.id)}</p>'
        f'<p>底图 <a href="{escape(base_link)}">{escape(pair.base_id)}</a> · '
        f'观察片 <a href="{escape(overlay_link)}">{escape(pair.overlay_id)}</a></p>'
        f'{alert}{_grid(view.frame, items)}<h2>键盘选格</h2>'
        f'{render_keyboard_controls(pair.pair_id, view.cells)}</section>'
    ))


def render_single_edition(received, edition_id):
    edition = get_received_edition(received, edition_id)
    items = []
    for position in edition.frame.positions():
        cell = edition.coverage.cell_at(position)
        if cell.kind == CellKind.SPECIMEN:
            label = edition.specimens[cell.specimen_id].name
        elif cell.kind == CellKind.TRANSPARENT:
            label = '透明孔'
        else:
            label = '留白'
        items.append(_cell(position, cell.kind.value, label, ''))
    layer = '底图' if edition.layer == 'base' else '观察片'
    return document('单层实收图', (
        f'<p>{layer} <code>{escape(edition_id)}</code> · 原修订 <code>{escape(edition.revision_id)}</code>'
        f' · 图框 {escape(edition.frame.id)}</p>{_grid(edition.frame, items)}'
    ))
