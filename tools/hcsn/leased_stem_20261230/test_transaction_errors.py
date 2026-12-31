"""Real SQLite transaction failures preserve the cause and permit later work."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from .owner import Owner


class TransactionErrorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.owner = Owner(Path(directory.name) / "owner.sqlite3")
        self.addCleanup(self.owner.close)
        self.owner.db.execute("CREATE TABLE transaction_probe(value INTEGER NOT NULL)")

    def test_sqlite_automatic_rollback_preserves_original_error_and_reuses_connection(self):
        self.owner.db.execute("""
            CREATE TRIGGER transaction_abort BEFORE INSERT ON transaction_probe
            WHEN NEW.value = 2 BEGIN
              SELECT RAISE(ROLLBACK, 'original SQLite automatic rollback');
            END
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError,
                                    "^original SQLite automatic rollback$"):
            with self.owner.transaction():
                self.owner.db.execute("INSERT INTO transaction_probe VALUES(1)")
                self.owner.db.execute("INSERT INTO transaction_probe VALUES(2)")
        self.assertFalse(self.owner.db.in_transaction)
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_probe").fetchall(), [])
        with self.owner.transaction():
            self.owner.db.execute("INSERT INTO transaction_probe VALUES(3)")
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_probe").fetchall(), [(3,)])

    def test_deferred_commit_failure_rolls_back_body_and_reuses_connection(self):
        self.owner.db.executescript("""
            CREATE TABLE transaction_parent(id INTEGER PRIMARY KEY);
            CREATE TABLE transaction_child(
              parent INTEGER REFERENCES transaction_parent(id)
              DEFERRABLE INITIALLY DEFERRED);
        """)
        body_completed = False
        with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY constraint failed"):
            with self.owner.transaction():
                self.owner.db.execute("INSERT INTO transaction_probe VALUES(7)")
                self.owner.db.execute("INSERT INTO transaction_child VALUES(42)")
                body_completed = True
        self.assertTrue(body_completed)
        self.assertFalse(self.owner.db.in_transaction)
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_probe").fetchall(), [])
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_child").fetchall(), [])
        with self.owner.transaction():
            self.owner.db.execute("INSERT INTO transaction_parent VALUES(42)")
            self.owner.db.execute("INSERT INTO transaction_child VALUES(42)")
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_child").fetchall(), [(42,)])

    def test_base_exception_rolls_back_body_and_reuses_connection(self):
        class Cancelled(BaseException):
            pass

        with self.assertRaisesRegex(Cancelled, "controlled cancellation"):
            with self.owner.transaction():
                self.owner.db.execute("INSERT INTO transaction_probe VALUES(9)")
                raise Cancelled("controlled cancellation")
        self.assertFalse(self.owner.db.in_transaction)
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_probe").fetchall(), [])
        with self.owner.transaction():
            self.owner.db.execute("INSERT INTO transaction_probe VALUES(10)")
        self.assertEqual(self.owner.db.execute("SELECT * FROM transaction_probe").fetchall(), [(10,)])


if __name__ == "__main__":
    unittest.main()
