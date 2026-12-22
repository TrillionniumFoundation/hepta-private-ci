"""SQLite regressions for schema identity without changing quoted SQL text."""

from pathlib import Path
import sqlite3
import tempfile
import unittest

from control_engineering_v2 import EngineeringError, EngineeringStore
from control_engineering_v2.control_plane import (
    STORE_SCHEMA_VERSION,
    _schema_manifest,
    _schema_sql_path,
)


class SchemaSqlIdentityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-schema-identity-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def current_database(self, name, replacement=None):
        source = _schema_sql_path().read_text(encoding="utf-8")
        if replacement is not None:
            before, after = replacement
            self.assertEqual(source.count(before), 1)
            source = source.replace(before, after)
        path = self.directory / name
        connection = sqlite3.connect(path)
        try:
            connection.executescript(source)
            connection.execute(
                "INSERT INTO engineering_schema_meta VALUES(1,?,0)",
                (STORE_SCHEMA_VERSION,),
            )
            connection.execute(f"PRAGMA user_version={STORE_SCHEMA_VERSION}")
            connection.commit()
        finally:
            connection.close()
        return path

    def memory_schema(self, sql):
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.execute(sql)
        return connection

    def assert_distinct_literal_constraints(self, first, second, accepted_value):
        left = self.memory_schema(first)
        right = self.memory_schema(second)
        left.execute("INSERT INTO sample(value) VALUES(?)", (accepted_value,))
        with self.assertRaises(sqlite3.IntegrityError):
            right.execute("INSERT INTO sample(value) VALUES(?)", (accepted_value,))
        self.assertNotEqual(_schema_manifest(left), _schema_manifest(right))

    def test_unmodified_version10_store_reopens(self):
        path = self.current_database("valid.sqlite3")
        for _ in range(2):
            with EngineeringStore(path) as store:
                self.assertEqual(store.connection.execute(
                    "SELECT singleton,schema_version,updated_unix_ns "
                    "FROM engineering_schema_meta"
                ).fetchone()[:], (1, STORE_SCHEMA_VERSION, 0))

    def test_current_schema_literal_case_drift_is_rejected_without_mutation(self):
        before = "CHECK(state IN ('active','released','revoked','expired'))"
        after = "CHECK(state IN ('ACTIVE','released','revoked','expired'))"
        valid = self.current_database("valid-control.sqlite3")
        with EngineeringStore(valid):
            pass
        path = self.current_database("changed.sqlite3", (before, after))
        original = path.read_bytes()
        with self.assertRaisesRegex(
            EngineeringError, "^store_schema_definition_mismatch$"
        ):
            with EngineeringStore(path):
                pass
        self.assertEqual(path.read_bytes(), original)

    def test_literal_whitespace_is_not_equivalent(self):
        self.assert_distinct_literal_constraints(
            "CREATE TABLE sample(value TEXT CHECK(value IN ('alpha  beta')))",
            "CREATE TABLE sample(value TEXT CHECK(value IN ('alpha beta')))",
            "alpha  beta",
        )

    def test_if_not_exists_inside_a_literal_is_not_removed(self):
        self.assert_distinct_literal_constraints(
            "CREATE TABLE sample(value TEXT CHECK(value IN ('IF NOT EXISTS')))",
            "CREATE TABLE sample(value TEXT CHECK(value IN ('')))",
            "IF NOT EXISTS",
        )

    def test_doubled_quotes_do_not_expose_literal_whitespace(self):
        self.assert_distinct_literal_constraints(
            "CREATE TABLE sample(value TEXT CHECK(value IN ('can''t  stop')))",
            "CREATE TABLE sample(value TEXT CHECK(value IN ('can''t stop')))",
            "can't  stop",
        )

    def test_quoted_identifier_contents_are_preserved(self):
        for quote_start, quote_end in (('"', '"'), ("[", "]"), (chr(96), chr(96))):
            with self.subTest(quote_start=quote_start):
                left = self.memory_schema(
                    f"CREATE TABLE sample({quote_start}MiXeD  Label{quote_end} TEXT)"
                )
                right = self.memory_schema(
                    f"CREATE TABLE sample({quote_start}mixed label{quote_end} TEXT)"
                )
                self.assertNotEqual(
                    left.execute("PRAGMA table_info(sample)").fetchall(),
                    right.execute("PRAGMA table_info(sample)").fetchall(),
                )
                self.assertNotEqual(_schema_manifest(left), _schema_manifest(right))

    def test_keyword_case_and_outer_whitespace_remain_equivalent(self):
        left = self.memory_schema(
            "CREATE TABLE IF NOT EXISTS sample(value TEXT CHECK(value IN ('active')))"
        )
        right = self.memory_schema(
            "create   table sample(value  text check(value in ('active')))"
        )
        left.execute("INSERT INTO sample VALUES('active')")
        right.execute("INSERT INTO sample VALUES('active')")
        self.assertEqual(_schema_manifest(left), _schema_manifest(right))

    def test_comments_do_not_change_following_literal_boundaries(self):
        for comment in ("/* an unmatched ' quote */", "-- an unmatched ' quote\n"):
            with self.subTest(comment=comment):
                self.assert_distinct_literal_constraints(
                    f"CREATE TABLE sample(value TEXT CHECK(value IN ({comment}'active')))",
                    f"CREATE TABLE sample(value TEXT CHECK(value IN ({comment}'ACTIVE')))",
                    "active",
                )


if __name__ == "__main__":
    unittest.main()
