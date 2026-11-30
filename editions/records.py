class EditionStore:
    def __init__(self, connection):
        self.db = connection

    def initialize(self, *, issued=False, received=False):
        if issued:
            self.db.execute('''CREATE TABLE IF NOT EXISTS issued_editions (
                edition_id TEXT PRIMARY KEY, bundle TEXT NOT NULL
            )''')
        if received:
            self.db.execute('''CREATE TABLE IF NOT EXISTS received_editions (
                edition_id TEXT PRIMARY KEY, bundle TEXT NOT NULL
            )''')

    def insert_issued(self, edition_id, bundle):
        with self.db:
            self.db.execute('INSERT INTO issued_editions VALUES (?, ?)', (edition_id, bundle))

    def get_issued(self, edition_id):
        row = self.db.execute(
            'SELECT bundle FROM issued_editions WHERE edition_id = ?', (edition_id,)
        ).fetchone()
        if row is None:
            raise KeyError('edition_not_found')
        return row[0]

    def register_received(self, edition_id, bundle):
        with self.db:
            self.db.execute(
                'INSERT INTO received_editions VALUES (?, ?) ON CONFLICT(edition_id) DO NOTHING',
                (edition_id, bundle),
            )
            if self.get_received(edition_id) != bundle:
                raise ValueError('edition_conflict')
        return edition_id

    def get_received(self, edition_id):
        row = self.db.execute(
            'SELECT bundle FROM received_editions WHERE edition_id = ?', (edition_id,)
        ).fetchone()
        if row is None:
            raise KeyError('received_edition_not_found')
        return row[0]
