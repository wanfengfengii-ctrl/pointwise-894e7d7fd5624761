from uuid import uuid4

from drafts.catalog import Specimen
from drafts.grid import CellKind, GridCell, GridFrame, GridPosition


class RevisionStore:
    def __init__(self, connection):
        self.db = connection

    def initialize(self):
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS draft_revisions (
                id TEXT PRIMARY KEY, frame_id TEXT NOT NULL, rows INTEGER NOT NULL,
                columns INTEGER NOT NULL, layer TEXT NOT NULL CHECK (layer IN ('base', 'overlay'))
            );
            CREATE TABLE IF NOT EXISTS draft_cells (
                revision_id TEXT NOT NULL REFERENCES draft_revisions(id),
                row_no INTEGER NOT NULL, column_no INTEGER NOT NULL,
                kind TEXT NOT NULL, specimen_id TEXT,
                PRIMARY KEY (revision_id, row_no, column_no)
            );
            CREATE TABLE IF NOT EXISTS draft_specimens (
                revision_id TEXT NOT NULL REFERENCES draft_revisions(id),
                specimen_id TEXT NOT NULL, name TEXT NOT NULL,
                PRIMARY KEY (revision_id, specimen_id)
            );
        ''')

    def insert(self, frame, layer, cells, specimens):
        revision_id = f'R-{uuid4().hex}'
        with self.db:
            self.db.execute(
                'INSERT INTO draft_revisions VALUES (?, ?, ?, ?, ?)',
                (revision_id, frame.id, frame.rows, frame.columns, layer),
            )
            self.db.executemany(
                'INSERT INTO draft_cells VALUES (?, ?, ?, ?, ?)',
                ((revision_id, cell.position.row, cell.position.column, cell.kind, cell.specimen_id)
                 for cell in cells),
            )
            self.db.executemany(
                'INSERT INTO draft_specimens VALUES (?, ?, ?)',
                ((revision_id, specimen.id, specimen.name) for specimen in specimens),
            )
        return revision_id

    def get(self, revision_id):
        header = self.db.execute(
            'SELECT frame_id, rows, columns, layer FROM draft_revisions WHERE id = ?', (revision_id,)
        ).fetchone()
        if header is None:
            raise KeyError('revision_not_found')
        cells = tuple(
            GridCell(GridPosition(row, column), CellKind(kind), specimen_id)
            for row, column, kind, specimen_id in self.db.execute(
                '''SELECT row_no, column_no, kind, specimen_id FROM draft_cells
                   WHERE revision_id = ? ORDER BY row_no, column_no''', (revision_id,)
            )
        )
        specimens = tuple(Specimen(*row) for row in self.db.execute(
            'SELECT specimen_id, name FROM draft_specimens WHERE revision_id = ? ORDER BY specimen_id',
            (revision_id,),
        ))
        return GridFrame(*header[:3]), header[3], cells, specimens
