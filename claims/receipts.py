from dataclasses import dataclass
from uuid import uuid4

from claims.provenance import ClaimProvenance
from drafts.grid import GridPosition


@dataclass(frozen=True, slots=True)
class Receipt:
    receipt_id: str
    provenance: ClaimProvenance


class ReceiptStore:
    def __init__(self, connection):
        self.db = connection

    def initialize(self):
        self.db.execute('''CREATE TABLE IF NOT EXISTS claim_receipts (
            receipt_id TEXT PRIMARY KEY, pair_id TEXT NOT NULL REFERENCES fixed_pairs(pair_id),
            row_no INTEGER NOT NULL, column_no INTEGER NOT NULL, specimen_id TEXT NOT NULL,
            base_id TEXT NOT NULL, overlay_id TEXT NOT NULL, source_id TEXT NOT NULL,
            CHECK (source_id = base_id OR source_id = overlay_id)
        )''')

    def insert(self, provenance):
        receipt = Receipt(f'C-{uuid4().hex}', provenance)
        with self.db:
            self.db.execute(
                'INSERT INTO claim_receipts VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (receipt.receipt_id, provenance.pair_id, provenance.position.row, provenance.position.column,
                 provenance.specimen_id, provenance.base_id, provenance.overlay_id, provenance.source_id),
            )
        return receipt

    def get(self, receipt_id):
        row = self.db.execute(
            '''SELECT pair_id, row_no, column_no, specimen_id, base_id, overlay_id, source_id
               FROM claim_receipts WHERE receipt_id = ?''', (receipt_id,)
        ).fetchone()
        if row is None:
            raise KeyError('receipt_not_found')
        pair_id, row_no, column_no, specimen_id, base_id, overlay_id, source_id = row
        provenance = ClaimProvenance(pair_id, GridPosition(row_no, column_no), specimen_id,
                                     base_id, overlay_id, source_id)
        return Receipt(receipt_id, provenance)
