def require_aligned_pair(base, overlay):
    if base.layer != 'base' or overlay.layer != 'overlay':
        raise ValueError('invalid_layer_order')
    if base.frame.id != overlay.frame.id:
        raise ValueError('different_frame_identity')
    if base.frame != overlay.frame:
        raise ValueError('different_frame_dimensions')
    return base.frame
