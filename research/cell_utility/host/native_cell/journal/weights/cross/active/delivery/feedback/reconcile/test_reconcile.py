"""Independent worker and real synthetic host tests, separate from the panel."""
from pathlib import Path
import os
import sqlite3
from contextlib import closing
from tempfile import TemporaryDirectory
import unittest

from .run import lifecycle, setup
from .client import send

ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


class OneEffect(unittest.TestCase):
    def test_conditional(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            setup(folder, True)
            self.assertEqual(send(folder, "Q"), "0")
            self.assertEqual(send(folder, "A"), "N")
            with closing(sqlite3.connect(folder/"flow.db")) as db, db:
                db.execute("UPDATE flow SET launch=1,attempt=1,execute=1")
            self.assertEqual(send(folder, "A"), "Y")
            self.assertEqual(send(folder, "A"), "Y")
            self.assertEqual(send(folder, "Q"), "Y")
            self.assertEqual(send(folder, "U"), "?")
            with closing(sqlite3.connect(folder/"service.db")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM operation").fetchone(), (1,))


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local native programs")
class Host(unittest.TestCase):
    def paths(self):
        return tuple(Path(os.environ[k]) for k in ENV)

    def test_recover_claim(self):
        a, b, c = [r["counts"] for r in lifecycle(self.paths(), "learned")["rows"]]
        self.assertEqual((a["evidence"], a["done"], a["credited"]), (1, 0, 0))
        self.assertEqual((b["active"], c["active"], c["credited"]), (1, 1, 1))
        self.assertEqual(c["learned"], 1)

    def test_retract(self):
        data = lifecycle(self.paths(), "live")["rows"]
        for row in data:
            c = row["counts"]
            self.assertEqual((c["actual"], c["done"], c["credited"]), (1, 1, 1))
            self.assertEqual((c["evidence"], c["learned"], c["active"]), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
