from html import escape
from urllib.parse import urlencode

from pairs.lookup import lookup_visible_cell
from reader.forms import render_confirm_form
from reader.page import document, open_reader_page


def select_cell(received, pairs, target):
    _, cell = lookup_visible_cell(received, pairs, target.pair_id, target.position)
    if cell.specimen is None:
        return 422, open_reader_page(received, pairs, target.pair_id, '这一格没有可选标本。')
    return 200, render_confirmation(target, cell)


def render_confirmation(target, cell):
    position = target.position
    specimen = cell.specimen
    source = escape(cell.source_id)
    back_link = '/view?' + urlencode({'pair_id': target.pair_id})
    return document('核对拟领标本', (
        f'<section data-specimen="{escape(specimen.id)}" data-source="{source}">'
        f'<p>第 {position.row} 行第 {position.column} 列 · {escape(specimen.name)} '
        f'<code>{escape(specimen.id)}</code></p><p>供物图件 <code>{source}</code></p>'
        f'<p>固定对 <code>{escape(target.pair_id)}</code></p>{render_confirm_form(target)}'
        f'<p><a href="{escape(back_link)}">返回原阅图页</a></p></section>'
    ))
