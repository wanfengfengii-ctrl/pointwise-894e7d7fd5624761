from pairs.alignment import require_aligned_pair
from pairs.lookup import load_received_pair


def register_pair(received, pairs, base_id, overlay_id):
    try:
        base, overlay = load_received_pair(received, base_id, overlay_id)
    except KeyError as exc:
        raise ValueError('pair_requires_received_editions') from exc
    require_aligned_pair(base, overlay)
    return pairs.insert(base.edition_id, overlay.edition_id)
