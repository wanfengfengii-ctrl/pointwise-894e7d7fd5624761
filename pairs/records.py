from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class FixedPair:
    pair_id: str
    base_id: str
    overlay_id: str


class PairStore:
    def __init__(self, connection):
        self.db = connection

    def initialize(self):
        self.db.execute('''CREATE TABLE IF NOT EXISTS fixed_pairs (
            pair_id TEXT PRIMARY KEY,
            base_id TEXT NOT NULL REFERENCES received_editions(edition_id),
            overlay_id TEXT NOT NULL REFERENCES received_editions(edition_id),
            CHECK (base_id <> overlay_id)
        )''')

    def insert(self, base_id, overlay_id):
        pair = FixedPair(f'P-{uuid4().hex}', base_id, overlay_id)
        with self.db:
            self.db.execute('INSERT INTO fixed_pairs VALUES (?, ?, ?)', (pair.pair_id, base_id, overlay_id))
        return pair

    def get(self, pair_id):
        row = self.db.execute(
            'SELECT pair_id, base_id, overlay_id FROM fixed_pairs WHERE pair_id = ?', (pair_id,)
        ).fetchone()
        if row is None:
            raise KeyError('pair_not_found')
        return FixedPair(*row)
