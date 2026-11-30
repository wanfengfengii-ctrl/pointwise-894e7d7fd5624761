from claims.provenance import build_provenance
from pairs.lookup import lookup_visible_cell


def confirm_claim(received, pairs, receipts, pair_id, position):
    pair, visible = lookup_visible_cell(received, pairs, pair_id, position)
    return receipts.insert(build_provenance(pair, visible))
