"""Additional permission for observing a later simulated user item, never an authorization to act."""
from stream_owner import opaque, require
from ..access import Gate


class Waiting(Gate):
    def __init__(self, path, create=False):
        super().__init__(path, create=create)
        if create:
            with self.host._transaction():
                self.host._store.db.execute("CREATE TABLE wait_scope(lease TEXT PRIMARY KEY)")

    def permit(self, pair, *, approved=False):
        require(approved is True, "extra approval required")
        with self.host._transaction():
            db = self.host._store.db
            db.execute("INSERT INTO wait_scope VALUES (?)", (opaque(pair[1]),))

    def withdraw(self, record):
        super().withdraw(record)
        with self.host._transaction():
            self.host._store.db.execute("DELETE FROM wait_scope WHERE lease=?", (opaque(record[1]),))

    def check_wait(self, grants, role):
        self.check(grants, role)
        with self.host._transaction():
            db = self.host._store.db
            if not db.execute("SELECT 1 FROM wait_scope WHERE lease=?",
                              (opaque(grants[role][1]),)).fetchone():
                raise PermissionError("no follow-up authorization")
