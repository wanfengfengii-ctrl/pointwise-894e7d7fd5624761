from editions.envelope import decode_edition, encode_edition


def intake_edition(received, bundle):
    edition = decode_edition(bundle)
    return received.register_received(edition.edition_id, encode_edition(edition))


def get_received_edition(received, edition_id):
    return decode_edition(received.get_received(edition_id))
