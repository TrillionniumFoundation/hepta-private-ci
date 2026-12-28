#!/usr/bin/env python3
"""Run actual historical SQL; this does not replace Rust owner tests."""

import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "codex-rs/hepta-automation"
SOURCE = "622ff06e19ac2d117cd70bde9169c3a7e790f174"


def catalog(path):
    return {int(p.name[:4]): p.read_bytes() for p in sorted(path.glob("*.sql"))}


def apply(connection, version, sql):
    pending = ""
    for line in sql.decode().splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            connection.execute(pending)
            pending = ""
    if pending.strip():
        connection.execute(pending)
    connection.execute("INSERT INTO _sqlx_migrations VALUES (?, ?, ?, 1, ?, ?)", (
        version, f"published-{version}", f"original-date-{version}",
        hashlib.sha384(sql).digest(), version * 7,
    ))


current = catalog(PACKAGE / "migrations")
legacy = catalog(PACKAGE / "legacy_migrations")
original = catalog(PACKAGE / "migrations/effect_original")
pq_sql = catalog(PACKAGE / "migrations/pq_original")
wire_sql = catalog(PACKAGE / "migrations/wire_original")
effect = {v: sql for v, sql in current.items() if v <= 22}
effect.update({23: legacy[24], 24: current[29], 25: current[30]})
effect.update(original)
pq = {v: sql for v, sql in effect.items() if v <= 19}
pq.update(pq_sql)
pq.update({destination: effect[source] for source, destination in [(21, 23), (22, 24), (23, 25), (24, 26), (25, 27)]})
pq.update({v: sql for v, sql in effect.items() if 29 <= v <= 33})
wire = {v: sql for v, sql in effect.items() if v <= 25}
wire.update(wire_sql)
wire.update({source + 2: effect[source] for source in range(26, 31)})
wire[33] = effect[33]

for path in sorted((PACKAGE / "migrations").glob("*.sql")):
    if int(path.name[:4]) <= 31:
        published = subprocess.check_output(["git", "-C", str(ROOT), "show", f"3ce7b726153ac659a8b72e7728b385301da699f0:{path.relative_to(ROOT)}"])
        assert published == path.read_bytes(), path
for line in subprocess.check_output(["git", "-C", str(ROOT), "ls-tree", "-r", SOURCE, "--", "codex-rs/hepta-automation/migrations"], text=True).splitlines():
    meta, path = line.split("\t")
    if "/pq_original/" not in path and "/wire_original/" not in path:
        version = int(path.rsplit("/", 1)[1][:4])
        blob = hashlib.sha1(b"blob " + str(len(effect[version])).encode() + b"\0" + effect[version]).hexdigest()
        assert blob == meta.split()[2], (version, blob)

profiles = {"current": current, "effect": effect, "pq": pq, "wire": wire}
cases = []
for name, historical in profiles.items():
    complete = dict(historical)
    if name != "current":
        complete.update({destination: current[source] for source, destination in [(25, 34), (26, 35), (27, 36), (28, 37)]})
        complete.update({38: legacy[31], 39: current[39]})
    targets = [v for v in historical if 19 <= v <= (31 if name == "current" else 33)]
    for target in targets:
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("CREATE TABLE _sqlx_migrations(version INTEGER PRIMARY KEY, description TEXT, installed_on TEXT, success INTEGER, checksum BLOB, execution_time INTEGER)")
        for version, sql in sorted(historical.items()):
            if version > target:
                break
            apply(connection, version, sql)
            if version == 1:
                connection.execute("INSERT INTO automation_meta VALUES (1,1,'018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12')")
        before = connection.execute("SELECT * FROM _sqlx_migrations ORDER BY version").fetchall()
        connection.execute("BEGIN IMMEDIATE")
        for version, sql in sorted(complete.items()):
            if version > target:
                apply(connection, version, sql)
        connection.execute("COMMIT")
        after = connection.execute("SELECT * FROM _sqlx_migrations ORDER BY version").fetchall()
        assert after[:len(before)] == before, (name, target, "published journal changed")
        assert connection.execute("SELECT schema_version FROM automation_meta").fetchone() == (39,), (name, target)
        assert connection.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        for table in ["taskflow_effect_provider_bindings", "taskflow_native_cursors", "circuit_learning_outbox_v1"]:
            assert connection.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (table,)).fetchone() == (1,)
        assert not connection.execute("SELECT 1 FROM sqlite_schema WHERE name='bounded_circuit_learning_outbox_v1'").fetchone()
        cases.append({"catalog": name, "prefix": target, "preserved_journal_rows": len(before), "final_journal_rows": len(after), "schema": 39})
        connection.close()

result = {"scope": "Actual SQLite SQL execution; Rust owner selection and runtime tests remain required", "sqlite_version": sqlite3.sqlite_version, "current_original_sql_unchanged": 31, "effect_catalog_original_blobs_verified": 33, "cases": cases}
output = ROOT / "qa/rust-consolidation/automation-catalog-sql-validation.json"
output.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({"sqlite_version": sqlite3.sqlite_version, "cases": len(cases), "result": str(output)}))
