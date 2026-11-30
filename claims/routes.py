from html import escape
from urllib.parse import urlencode

from claims.acceptance import confirm_claim
from reader.forms import parse_selection_target


def handle_confirm(received, pairs, receipts, fields):
    target = parse_selection_target(fields)
    return confirm_claim(received, pairs, receipts, target.pair_id, target.position)


def handle_receipt(receipts, receipt_id):
    return receipts.get(receipt_id)


def receipt_data(receipt):
    provenance = receipt.provenance
    return {
        'receipt_id': receipt.receipt_id, 'pair_id': provenance.pair_id,
        'row': provenance.position.row, 'column': provenance.position.column,
        'specimen_id': provenance.specimen_id, 'base_id': provenance.base_id,
        'overlay_id': provenance.overlay_id, 'source_id': provenance.source_id,
    }


def render_receipt(receipt):
    data = receipt_data(receipt)
    labels = {
        'receipt_id': '领件原号', 'pair_id': '固定对', 'row': '行', 'column': '列',
        'specimen_id': '原标本', 'base_id': '底图原号', 'overlay_id': '观察片原号', 'source_id': '供物图件',
    }
    fields = ''.join(f'<dt>{label}</dt><dd><code>{escape(str(data[key]))}</code></dd>'
                     for key, label in labels.items())
    receipt_link = '/receipt?' + urlencode({'receipt_id': receipt.receipt_id})
    return f'<dl>{fields}</dl><p><a href="{escape(receipt_link)}">按原号重查</a></p>'
