from dataclasses import dataclass

from drafts.grid import GridFrame, require_identifier


@dataclass(frozen=True, slots=True)
class Specimen:
    id: str
    name: str

    def __post_init__(self):
        require_identifier(self.id)
        if not isinstance(self.name, str) or not self.name.strip() or len(self.name) > 120:
            raise ValueError('invalid_specimen_name')


class Catalog:
    def __init__(self, connection):
        self.db = connection

    def initialize(self):
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS catalog_frames (
                id TEXT PRIMARY KEY, rows INTEGER NOT NULL, columns INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS catalog_specimens (
                id TEXT PRIMARY KEY, name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS catalog_imports (version TEXT PRIMARY KEY);
        ''')

    def get_frame(self, frame_id):
        row = self.db.execute(
            'SELECT id, rows, columns FROM catalog_frames WHERE id = ?', (frame_id,)
        ).fetchone()
        if row is None:
            raise ValueError('unknown_frame')
        return GridFrame(*row)

    def get_specimen(self, specimen_id):
        row = self.db.execute(
            'SELECT id, name FROM catalog_specimens WHERE id = ?', (specimen_id,)
        ).fetchone()
        if row is None:
            raise ValueError('unknown_specimen')
        return Specimen(*row)

    def list_frames(self):
        return tuple(GridFrame(*row) for row in self.db.execute(
            'SELECT id, rows, columns FROM catalog_frames ORDER BY id'
        ))

    def list_specimens(self):
        return tuple(Specimen(*row) for row in self.db.execute(
            'SELECT id, name FROM catalog_specimens ORDER BY id'
        ))

    def import_sample_catalog(self, data):
        version = require_identifier(data['version'])
        frames = tuple(GridFrame(**frame) for frame in data['frames'])
        specimens = tuple(Specimen(**specimen) for specimen in data['specimens'])
        if len({frame.id for frame in frames}) != len(frames):
            raise ValueError('duplicate_sample_frame')
        if len({specimen.id for specimen in specimens}) != len(specimens):
            raise ValueError('duplicate_sample_specimen')
        with self.db:
            marker = self.db.execute(
                'INSERT INTO catalog_imports VALUES (?) ON CONFLICT(version) DO NOTHING', (version,)
            )
            if marker.rowcount == 0:
                return False
            self.db.executemany(
                'INSERT INTO catalog_frames VALUES (?, ?, ?) ON CONFLICT(id) DO NOTHING',
                ((frame.id, frame.rows, frame.columns) for frame in frames),
            )
            self.db.executemany(
                'INSERT INTO catalog_specimens VALUES (?, ?) ON CONFLICT(id) DO NOTHING',
                ((specimen.id, specimen.name) for specimen in specimens),
            )
        return True
