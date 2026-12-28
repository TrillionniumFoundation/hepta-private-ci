"""Replay exact historical Memory DDL; this does not activate a Rust writer."""

import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "qa/rust-consolidation/legacy-arm-lineage-source-manifest.json"
MANIFEST = json.loads(MANIFEST_PATH.read_text())
CANONICAL = MANIFEST["canonical_comparison_commit"]
OWNER = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12"
CONSUMER = "019153a4-3088-7e03-a56a-9b1964f75dd3"


def git_bytes(path):
    return subprocess.check_output(["git", "show", f"{CANONICAL}:{path}"], cwd=ROOT)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def original_bytes(entry):
    if "retained_path" in entry:
        data = (ROOT / entry["retained_path"]).read_bytes()
    else:
        data = git_bytes(entry["canonical_path"])
    assert blob(data) == entry["git_blob"], entry
    assert hashlib.sha384(data).hexdigest() == entry["sha384"], entry
    return data


def execute_statements(connection, sql):
    # Preserve the real enclosing transaction; executescript would commit it.
    statement = ""
    for character in sql:
        statement += character
        if character == ";" and sqlite3.complete_statement(statement):
            connection.execute(statement)
            statement = ""
    assert not statement.strip(), statement


def record(connection, version, description, data):
    connection.execute(
        "INSERT INTO _sqlx_migrations VALUES (?, ?, ?, 1, ?, ?)",
        (
            version,
            description,
            f"2020-01-{version:02} 00:00:00",
            hashlib.sha384(data).digest(),
            version * 100,
        ),
    )


def migrate(connection, version, description, data):
    connection.execute("BEGIN IMMEDIATE")
    execute_statements(connection, data.decode())
    record(connection, version, description, data)
    connection.execute("COMMIT")


def empty_database():
    connection = sqlite3.connect(":memory:", isolation_level=None)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA recursive_triggers = ON")
    connection.execute(
        "CREATE TABLE _sqlx_migrations (version BIGINT PRIMARY KEY, "
        "description TEXT NOT NULL, installed_on TIMESTAMP NOT NULL, "
        "success BOOLEAN NOT NULL, checksum BLOB NOT NULL, execution_time BIGINT NOT NULL)"
    )
    return connection


def historical_objects(version):
    absent = set()
    if version == 18:
        absent.update(
            [
                "cognitive_local_outbox_hos2_delivery",
                "cognitive_operation_pre_boundary_rejections",
                "cognitive_operation_pre_boundary_rejections_no_delete",
                "cognitive_operation_pre_boundary_rejections_no_update",
            ]
        )
    if version <= 21:
        absent.add("cognitive_operation_destination_terminal_no_reinsert")
    return [entry for entry in MANIFEST["required_schema_objects"] if entry[0] not in absent]


def oracle(connection, objects):
    digest = hashlib.sha256()

    def frame(value):
        digest.update(struct.pack(">Q", len(value)))
        digest.update(value)

    frame(b"hepta:cognitive:required-schema-oracle:v1")
    frame(struct.pack(">Q", len(objects)))
    for name, expected in sorted(objects):
        row = connection.execute("SELECT type, sql FROM sqlite_schema WHERE name = ?", (name,)).fetchone()
        assert row and row[0] == expected, (name, row)
        for item in (name, *row):
            frame(item.encode())
    return digest.hexdigest()


def ledger(connection):
    return connection.execute("SELECT * FROM _sqlx_migrations ORDER BY version").fetchall()


def identities(connection):
    return connection.execute(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version"
    ).fetchall()


def seed(connection):
    connection.execute(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
        (OWNER,),
    )
    connection.execute(
        "INSERT INTO memory_federation_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("retained-owner-row", 1, 1, OWNER, CONSUMER, "workspace_private", "1" * 64,
         "2" * 64, "grant", 10, 20, 10),
    )
    connection.execute("INSERT INTO memory_federation_heads VALUES ('retained-owner-row', 1)")


def retained_rows(connection):
    return tuple(
        connection.execute(f"SELECT * FROM {table} ORDER BY capability_id, revision").fetchall()
        for table in ["memory_federation_events", "memory_federation_heads"]
    )


def canonical_migrations():
    names = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", CANONICAL, "codex-rs/hepta-memory/migrations"],
        cwd=ROOT, text=True,
    ).splitlines()
    return {int(Path(name).name.split("_", 1)[0]): name for name in names}


def current_schema():
    source = git_bytes("codex-rs/hepta-memory/src/cognitive_store.rs").decode()
    section = source.split("const REQUIRED_SCHEMA_OBJECTS: &[(&str, &str)] = &[", 1)[1].split("\n];", 1)[0]
    objects = re.findall(r'\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,?\s*\)', section)
    expected = re.search(r'const REQUIRED_SCHEMA_ORACLE_SHA256: &str =\s*"([a-f0-9]+)";', source).group(1)
    return objects, expected


def main():
    canonical = canonical_migrations()
    assert sorted(canonical) == list(range(1, 28))
    current_objects, current_oracle = current_schema()
    connection = empty_database()
    observed = {}
    saved_22_identities = None
    for entry in MANIFEST["migrations"]:
        version = entry["version"]
        migrate(connection, version, entry["description"], original_bytes(entry))
        if version == 17:
            seed(connection)
        if version >= 18:
            actual = oracle(connection, historical_objects(version))
            assert actual == MANIFEST["schema_oracles"][str(version)], (version, actual)
            observed[str(version)] = actual
        if version == 22:
            saved_22_identities = identities(connection)
    original_ledger = ledger(connection)
    original_rows = retained_rows(connection)
    historical_23_missing_current_objects = [
        name for name, _ in current_objects
        if not connection.execute("SELECT 1 FROM sqlite_schema WHERE name = ?", (name,)).fetchone()
    ]
    assert historical_23_missing_current_objects
    assert observed["23"] != current_oracle

    # Design proof only: these are missing suffixes appended to an exact old
    # image. No historical row is renumbered, relabelled, deleted, or rehashed.
    candidate_append = []
    for version, source_version in [(24, 22), (25, 23), (26, 24), (27, 26)]:
        path = canonical[source_version]
        data = git_bytes(path)
        description = Path(path).stem.split("_", 1)[1].replace("_", " ")
        migrate(connection, version, description, data)
        candidate_append.append(
            {"version": version, "source_version": source_version, "source_path": path,
             "description": description, "git_blob": blob(data), "sha384": hashlib.sha384(data).hexdigest()}
        )
    assert ledger(connection)[:23] == original_ledger
    assert retained_rows(connection) == original_rows
    assert oracle(connection, current_objects) == current_oracle
    assert connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    ordinary = empty_database()
    for version, path in canonical.items():
        migrate(ordinary, version, Path(path).stem.split("_", 1)[1].replace("_", " "), git_bytes(path))
    assert oracle(ordinary, current_objects) == current_oracle
    assert identities(connection) != identities(ordinary)

    replay = empty_database()
    for version in range(1, 18):
        path = canonical[version]
        migrate(replay, version, Path(path).stem.split("_", 1)[1].replace("_", " "), git_bytes(path))
    for version, source_version in [(18, 19), (19, 25), (20, 18), (21, 20), (22, 21)]:
        path = canonical[source_version]
        if version in (21, 22):
            name = {
                21: "0021_application_retirement_ack.sql",
                22: "0022_notes_fence_exclusion.sql",
            }[version]
            path = f"codex-rs/hepta-memory/historical_migrations/replay/{name}"
        migrate(replay, version, Path(path).stem.split("_", 1)[1].replace("_", " "), git_bytes(path))
    assert oracle(replay, historical_objects(22)) == observed["22"]
    assert identities(replay) != saved_22_identities

    print(json.dumps({
        "source_commit": MANIFEST["source_commit"],
        "canonical_comparison_commit": CANONICAL,
        "sqlite_version": sqlite3.sqlite_version,
        "validation_kind": "real in-memory SQLite DDL and exact migration rows; no Rust or production database execution",
        "observed_historical_oracles": observed,
        "historical_23_missing_current_objects": historical_23_missing_current_objects,
        "old_23_schema_is_current_27": False,
        "reconciled_22_and_replay_22_have_same_ddl_but_distinct_exact_ledgers": True,
        "candidate_append": candidate_append,
        "candidate_retains_all_six_original_ledger_columns": True,
        "candidate_retains_original_federation_rows": True,
        "candidate_schema_oracle": current_oracle,
        "candidate_and_canonical_27_ledgers_are_distinct": True,
        "runtime_transition_activated": False,
        "host_Current_ACK_protocol_validated": False,
    }, indent=2))


if __name__ == "__main__":
    main()
