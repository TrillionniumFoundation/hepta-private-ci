"""Exercise PR 8692 migration SQL with real SQLite, without claiming Rust execution."""

import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[2]
CRATE = ROOT / "codex-rs/hepta-memory"
BASE = "db09e69ed82b8705ed588c56573ff5b3fbb2b920"
DONOR = "2cb1c649daca80cd039375803b9ba4c066eb5b90"
ORIGINAL_BLOB = "6dd942d008953ecf4735b2f48278c72322aa7912"
OLD_ORACLE = "f3aaa82dee3eb17265c35058d1057d5eb42f7f29b8404191b46cd12488291adb"
NEW_ORACLE = "c3ab97529ad553eccd70604d6f8a56ceddb7325517bcbaffd03e9fe6eb6af246"
OWNER = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12"
CONSUMER = "019153a4-3088-7e03-a56a-9b1964f75dd3"
MIGRATIONS = sorted((CRATE / "migrations").glob("*.sql"))
TERMINAL = CRATE / "migrations/0027_federation_terminal_revision.sql"
ORIGINAL = CRATE / "historical_migrations/federation/0017_federation_terminal_revision.sql"


def git_bytes(spec):
    return subprocess.check_output(["git", "show", spec], cwd=ROOT)


def objects_from(source):
    section = source.split("const REQUIRED_SCHEMA_OBJECTS: &[(&str, &str)] = &[", 1)[1]
    section = section.split("\n];", 1)[0]
    return re.findall(r'\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,?\s*\)', section)


OBJECTS = objects_from((CRATE / "src/cognitive_store.rs").read_text())


def schema_oracle(connection, objects=OBJECTS):
    digest = hashlib.sha256()

    def frame(value):
        digest.update(struct.pack(">Q", len(value)))
        digest.update(value)

    frame(b"hepta:cognitive:required-schema-oracle:v1")
    frame(struct.pack(">Q", len(objects)))
    for name, expected_type in sorted(objects):
        row = connection.execute(
            "SELECT type, sql FROM sqlite_schema WHERE name = ?", (name,)
        ).fetchone()
        assert row and row[0] == expected_type, (name, row)
        for part in (name, *row):
            frame(part.encode())
    return digest.hexdigest()


def execute_statements(connection, sql):
    # Unlike executescript(), this preserves the caller's actual transaction.
    statement = ""
    for character in sql:
        statement += character
        if character == ";" and sqlite3.complete_statement(statement):
            connection.execute(statement)
            statement = ""
    assert not statement.strip(), statement


def record_migration(connection, path, version):
    connection.execute(
        "INSERT INTO _sqlx_migrations "
        "(version, description, installed_on, success, checksum, execution_time) "
        "VALUES (?, ?, CURRENT_TIMESTAMP, 1, ?, 0)",
        (version, path.stem.split("_", 1)[1].replace("_", " "), hashlib.sha384(path.read_bytes()).digest()),
    )


def fixture(last=26, replay=False):
    connection = sqlite3.connect(":memory:", isolation_level=None)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA recursive_triggers = ON")
    connection.execute(
        "CREATE TABLE _sqlx_migrations (version BIGINT PRIMARY KEY, "
        "description TEXT NOT NULL, installed_on TIMESTAMP NOT NULL, "
        "success BOOLEAN NOT NULL, checksum BLOB NOT NULL, execution_time BIGINT NOT NULL)"
    )
    for path in MIGRATIONS:
        version = int(path.name.split("_", 1)[0])
        if version > last:
            break
        if replay and version in (20, 21):
            path = next((CRATE / "historical_migrations/replay").glob(f"{version + 1:04}_*.sql"))
        connection.execute("BEGIN IMMEDIATE")
        execute_statements(connection, path.read_text())
        record_migration(connection, path, version)
        connection.execute("COMMIT")
    connection.execute(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
        (OWNER,),
    )
    return connection


def seed(connection, count=1):
    connection.executemany(
        "INSERT INTO memory_federation_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [("fixture-capability", revision, revision, OWNER, CONSUMER, "workspace_private",
          "1" * 64, "2" * 64, "grant", revision * 10, revision * 10 + 10, revision * 10)
         for revision in range(1, count + 1)],
    )
    connection.execute("INSERT INTO memory_federation_heads VALUES (?, ?)", ("fixture-capability", count))


def image(connection):
    schema = connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name, tbl_name"
    ).fetchall()
    ledger = connection.execute("SELECT * FROM _sqlx_migrations ORDER BY version").fetchall()
    events = connection.execute("SELECT * FROM memory_federation_events ORDER BY capability_id, revision").fetchall()
    heads = connection.execute("SELECT * FROM memory_federation_heads ORDER BY capability_id").fetchall()
    extension = []
    if connection.execute("SELECT 1 FROM sqlite_schema WHERE name = 'federation_external_reference'").fetchone():
        extension = connection.execute("SELECT * FROM federation_external_reference ORDER BY row_id").fetchall()
    return schema, ledger, events, heads, extension


def migrate(connection):
    connection.execute("BEGIN IMMEDIATE")
    execute_statements(connection, TERMINAL.read_text())
    record_migration(connection, TERMINAL, 27)
    connection.execute("COMMIT")


def requires_guard_rejection(connection):
    before = image(connection)
    connection.execute("BEGIN IMMEDIATE")
    try:
        execute_statements(connection, TERMINAL.read_text())
    except sqlite3.IntegrityError as error:
        assert "compatible = 1" in str(error), error
        connection.execute("ROLLBACK")
    else:
        raise AssertionError("the migration did not reject the unowned dependency")
    assert image(connection) == before
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    assert connection.execute("SELECT name FROM temp.sqlite_schema").fetchall() == []


def main():
    assert [int(path.name.split("_", 1)[0]) for path in MIGRATIONS] == list(range(1, 28))
    assert len(OBJECTS) == 159
    original = ORIGINAL.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
    assert blob == ORIGINAL_BLOB
    manifest = []
    for path in MIGRATIONS[:-1]:
        relative = str(path.relative_to(ROOT))
        data = path.read_bytes()
        assert data == git_bytes(f"{BASE}:{relative}"), relative
        if int(path.name.split("_", 1)[0]) <= 16:
            assert data == git_bytes(f"{DONOR}:{relative}"), relative
        manifest.append({"path": relative, "sha256": hashlib.sha256(data).hexdigest(),
                         "sha384": hashlib.sha384(data).hexdigest()})

    checks = []
    for replay in (False, True):
        connection = fixture(replay=replay)
        assert schema_oracle(connection) == OLD_ORACLE
        seed(connection, 1024)
        before = image(connection)
        migrate(connection)
        after = image(connection)
        assert after[1][:-1] == before[1] and after[1][-1][0] == 27
        assert after[2:] == before[2:]
        unrelated = lambda rows: [row for row in rows if not (row[0] == "table" and row[1] in ("memory_federation_events", "memory_federation_heads"))]
        assert unrelated(after[0]) == unrelated(before[0])
        assert schema_oracle(connection) == NEW_ORACLE
        event = list(after[2][-1])
        event[1] = 1025
        try:
            connection.execute("INSERT INTO memory_federation_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", event)
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("ordinary grant used terminal slot 1025")
        event[8] = "revoke"
        connection.execute("INSERT INTO memory_federation_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", event)
        connection.execute("UPDATE memory_federation_heads SET revision = 1025")
        event[1] = 1026
        try:
            connection.execute("INSERT INTO memory_federation_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", event)
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("revision exceeded the terminal bound")
        for statement in ("UPDATE memory_federation_events SET generation = generation + 1",
                          "DELETE FROM memory_federation_events"):
            try:
                connection.execute(statement)
            except sqlite3.IntegrityError as error:
                assert "immutable" in str(error)
            else:
                raise AssertionError("event immutability trigger was lost")
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        checks.append(f"{'replay' if replay else 'canonical'}_26_to_27_preserves_history_and_terminal_bounds")
        connection.close()

    connection = fixture()
    seed(connection)
    before = image(connection)
    connection.execute("BEGIN IMMEDIATE")
    execute_statements(connection, TERMINAL.read_text())
    connection.execute("ROLLBACK")
    assert image(connection) == before
    checks.append("explicit_transaction_rollback_preserves_schema_rows_and_ledger")
    connection.close()

    connection = fixture(last=27)
    original_ledger = image(connection)[1][:23]
    assert connection.execute("SELECT COUNT(*) FROM memory_federation_events").fetchone() == (0,)
    connection.execute("BEGIN IMMEDIATE")
    execute_statements(connection,
                       "DROP TRIGGER cognitive_operation_pre_boundary_rejections_no_replace; "
                       "DROP TRIGGER cognitive_operation_destination_terminal_no_reinsert; "
                       "DROP TABLE replay_grant_effect_v1; "
                       "DROP TABLE memory_federation_heads; DROP TABLE memory_federation_events; "
                       "DELETE FROM _sqlx_migrations WHERE version IN (24, 25, 26, 27);")
    execute_statements(connection, (CRATE / "migrations/0002_memory_federation.sql").read_text())
    connection.execute("COMMIT")
    reference = fixture(last=23)
    assert image(connection)[0] == image(reference)[0]
    assert image(connection)[1] == original_ledger
    assert image(connection)[2:] == image(reference)[2:]
    checks.append("hos2_fixture_restores_actual_version_23_schema_and_original_ledger_prefix")
    reference.close()
    connection.close()

    connection = fixture()
    seed(connection)
    execute_statements(connection, "CREATE INDEX federation_local_extension ON memory_federation_events(generation); CREATE TRIGGER federation_local_observation AFTER INSERT ON memory_federation_heads BEGIN SELECT 1; END;")
    requires_guard_rejection(connection)
    checks.append("custom_index_and_trigger_rejected_before_mutation")
    connection.close()

    for parent, columns in (("MEMORY_FEDERATION_EVENTS", "capability_id, revision"),
                            ("Memory_Federation_Heads", "capability_id")):
        connection = fixture()
        seed(connection)
        connection.execute(
            "CREATE TABLE federation_external_reference (row_id TEXT PRIMARY KEY, capability_id TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL, "
            f"FOREIGN KEY ({columns}) REFERENCES {parent}({columns}) ON DELETE CASCADE) STRICT"
        )
        connection.execute("INSERT INTO federation_external_reference VALUES ('extension-row', 'fixture-capability', 1, 'user-data-must-survive')")
        requires_guard_rejection(connection)
        checks.append(f"incoming_{parent.lower()}_cascade_rejected_with_user_rows_unchanged")
        connection.close()

    donor_objects = objects_from(git_bytes(f"{DONOR}:codex-rs/hepta-memory/src/cognitive_store.rs").decode())
    connection = fixture(last=16)
    execute_statements(connection, ORIGINAL.read_text())
    assert schema_oracle(connection, donor_objects) == "1b54e19892c2b2a85322e83dd9c1f58381cf70b0a0d218a28cafef4eaa7b0d14"
    current_17 = next(path for path in MIGRATIONS if path.name.startswith("0017_"))
    assert hashlib.sha384(original).digest() != hashlib.sha384(current_17.read_bytes()).digest()
    checks.append("original_donor_17_reproduces_its_schema_and_has_a_distinct_immutable_checksum")
    connection.close()

    print(json.dumps({
        "base": BASE, "donor": DONOR, "sqlite_version": sqlite3.sqlite_version,
        "validation_kind": "real SQLite DDL and transactions; Rust/SQLx tests remain pending",
        "original_blob": blob, "old_oracle": OLD_ORACLE, "new_oracle": NEW_ORACLE,
        "required_schema_objects": len(OBJECTS), "checks": checks,
        "old_migrations": manifest,
        "old_chain_manifest_sha256": hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }, indent=2))


if __name__ == "__main__":
    main()
