"""Visible-history approval plus separate extensions for later simulated arrivals."""
from stream_owner import opaque
from ..follow.permission import Waiting as Base


class Waiting(Base):
    def check_wait(self, grants, role):
        super().check_wait(grants, role)
        with self.host._transaction():
            for label in ("G", "C"):
                if label in grants:
                    token = opaque(grants[label][1])
                    if not self.host._store.db.execute(
                            "SELECT 1 FROM wait_scope WHERE lease=?", (token,)).fetchone():
                        raise PermissionError("no training history extension")
