#!/usr/bin/env python3
"""ROOT-only bounded SQLite schema derivation; never a Rust/SQLx acceptance gate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sqlite3
import struct
import sys
import time

OLD_ORACLE = "8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8"
SOURCE_REF = "9b849ab60cb26677831b3fcac409317093e9585e"
PREFIX = b"hepta:cognitive:required-schema-oracle:v1"
EVENT_COLUMNS = (
    "capability_id, revision, generation, owner_agent_id, consumer_agent_id, "
    "scope_kind, owner_workspace_sha256, consumer_workspace_sha256, action, "
    "effective_at_unix_seconds, expires_at_unix_seconds, recorded_at_unix_seconds"
)
START_WALL = time.monotonic()
START_CPU = time.process_time()
CHECKS = 0


def require(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise RuntimeError(message)


def timeout_handler(signum, frame):
    raise TimeoutError("fixed schema-probe wall budget")


def apply_limit(which, requested_soft, requested_hard):
    old_soft, old_hard = resource.getrlimit(which)
    hard = requested_hard if old_hard == resource.RLIM_INFINITY else min(old_hard, requested_hard)
    soft = min(requested_soft, hard)
    if old_soft != resource.RLIM_INFINITY:
        soft = min(soft, old_soft)
    resource.setrlimit(which, (soft, hard))


def pins(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest(),
    }


def checked_read(item):
    path = Path(item["path"])
    expected = {key: item[key] for key in ("bytes", "sha256", "git_blob")}
    require(0 <= expected["bytes"] <= 1048576, "input file cap")
    require(path.is_file() and not path.is_symlink(), "regular pinned input required")
    with path.open("rb") as handle:
        data = handle.read(expected["bytes"] + 1)
    require(pins(data) == expected, "input identity: " + str(path))
    return data


def write_json(directory, name, value):
    encoded = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    require(len(encoded) <= 4 * 1024 * 1024, "JSON result cap")
    with (directory / name).open("xb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    return pins(encoded)


def frame(value):
    return struct.pack(">Q", len(value)) + value


def identity(connection, spec):
    entries = []
    for item in spec["required_objects_in_validation_order"]:
        row = connection.execute(
            "SELECT type, sql FROM sqlite_schema WHERE name = ? LIMIT 1",
            (item["name"],),
        ).fetchone()
        require(row is not None, "required object absent: " + item["name"])
        require(row[0] == item["type"] and isinstance(row[1], str) and bool(row[1]),
                "required definition class: " + item["name"])
        entries.append({"name": item["name"], "type": row[0], "sql": row[1]})
    entries.sort(key=lambda item: item["name"])
    hasher = hashlib.sha256()
    hasher.update(frame(PREFIX))
    hasher.update(frame(struct.pack(">Q", len(entries))))
    for item in entries:
        for key in ("name", "type", "sql"):
            hasher.update(frame(item[key].encode("utf-8")))
    return hasher.hexdigest(), entries


def connect(path, *, new=False):
    if new:
        require(not path.exists(), "fresh database required")
    else:
        require(path.is_file(), "existing isolated fixture required")
    connection = sqlite3.connect(str(path), timeout=2.0, isolation_level=None)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=FULL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA recursive_triggers=ON")
    require(connection.execute("PRAGMA foreign_keys").fetchone() == (1,), "foreign keys enabled")
    require(connection.execute("PRAGMA recursive_triggers").fetchone() == (1,),
            "recursive triggers enabled")
    require(connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal", "WAL mode")
    require(connection.execute("PRAGMA synchronous").fetchone() == (2,), "FULL synchronous")
    connection.set_progress_handler(
        lambda: int(time.monotonic() - START_WALL > 40), 10000
    )
    return connection


def apply_script(connection, source):
    require(not connection.in_transaction, "migration begins outside a transaction")
    try:
        connection.executescript("BEGIN IMMEDIATE;\n" + source + "\nCOMMIT;")
    except BaseException:
        if connection.in_transaction:
            connection.rollback()
        raise
    require(not connection.in_transaction, "migration transaction committed")


def integrity(connection):
    require(connection.execute("PRAGMA quick_check(1)").fetchall() == [("ok",)], "quick_check")
    require(connection.execute("PRAGMA foreign_key_check").fetchall() == [], "foreign_key_check")


def federation_image(connection):
    return {
        "events": connection.execute(
            "SELECT " + EVENT_COLUMNS
            + " FROM memory_federation_events ORDER BY capability_id, revision"
        ).fetchall(),
        "heads": connection.execute(
            "SELECT capability_id, revision FROM memory_federation_heads ORDER BY capability_id"
        ).fetchall(),
    }


def schema_image(connection):
    return connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name, tbl_name"
    ).fetchall()


def seed_normal_history(connection):
    # This is a typed-table migration fixture, not an owner API execution claim.
    owner = "00000000-0000-4000-8000-000000000047"
    consumer = "00000000-0000-4000-8000-000000000048"
    owner_workspace = hashlib.sha256(b"terminal.owner").hexdigest()
    consumer_workspace = hashlib.sha256(b"terminal.consumer").hexdigest()
    binding = hashlib.sha256()
    for value in (
        b"hepta:cognitive:federation-capability:v1", owner.encode(), consumer.encode(),
        b"workspace_private", owner_workspace.encode(), consumer_workspace.encode(),
    ):
        binding.update(frame(value))
    capability = "federation:v1:" + binding.hexdigest()
    rows = [
        (capability, revision, revision, owner, consumer, "workspace_private",
         owner_workspace, consumer_workspace, "grant", revision * 10, revision * 10 + 10, 100)
        for revision in range(1, 1025)
    ]
    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.execute(
            "INSERT INTO cognitive_meta(singleton, schema_version, owner_agent_id) VALUES(1,1,?)",
            (owner,),
        )
        connection.executemany(
            "INSERT INTO memory_federation_events(" + EVENT_COLUMNS + ") VALUES("
            + ",".join(["?"] * 12) + ")", rows,
        )
        connection.execute(
            "INSERT INTO memory_federation_heads(capability_id,revision) VALUES(?,1024)",
            (capability,),
        )
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return capability


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(45)
    apply_limit(resource.RLIMIT_CPU, 20, 21)
    apply_limit(resource.RLIMIT_AS, 512 * 1024 * 1024, 512 * 1024 * 1024)
    apply_limit(resource.RLIMIT_FSIZE, 16 * 1024 * 1024, 16 * 1024 * 1024)
    apply_limit(resource.RLIMIT_NOFILE, 64, 64)
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    input_path = Path(args.input)
    require(input_path.stat().st_size <= 65536, "bounded input descriptor")
    spec_input = json.loads(input_path.read_text(encoding="utf-8"))
    require(spec_input["schema"] == "hepta.federation-terminal.schema-probe.input.v1", "input schema")
    require(spec_input["source_ref"] == SOURCE_REF, "source ref")
    checked_read(spec_input["source"])
    spec = json.loads(checked_read(spec_input["oracle_spec"]))
    require(spec["old_oracle_sha256"] == OLD_ORACLE, "original oracle")
    require(len(spec["required_objects_in_validation_order"]) == 131, "131-object inventory")
    require(len({item["name"] for item in spec["required_objects_in_validation_order"]}) == 131,
            "unique inventory")
    migrations = spec_input["original_migrations"]
    require([item["version"] for item in migrations] == list(range(1, 17)), "exact old lineage")
    originals = [checked_read(item).decode("utf-8") for item in migrations]
    proposed = checked_read(spec_input["forward_migration"]).decode("utf-8")
    require("-- no-transaction" not in proposed and "-- no-transaction" not in "".join(originals),
            "transactional migration profile")
    out = Path(spec_input["output_directory"])
    require(out.is_absolute(), "absolute isolated output")
    out.mkdir(mode=0o700, exist_ok=False)
    write_json(out, "INPUT_OBSERVATION.json", {
        "input": pins(input_path.read_bytes()),
        "source": spec_input["source"],
        "original_migrations": migrations,
        "forward_migration": spec_input["forward_migration"],
        "oracle_spec": spec_input["oracle_spec"],
        "sqlite_version": sqlite3.sqlite_version,
        "python_version": sys.version,
        "limitations": ["Raw SQLite statements only; no SQLx ledger fabricated",
                        "No Rust owner API, pool, recovery admission, or CI execution"],
    })
    original_path = out / "original_16.sqlite3"
    old = connect(original_path, new=True)
    for sql in originals:
        apply_script(old, sql)
    old_hash, old_schema = identity(old, spec)
    write_json(out, "ORIGINAL_SCHEMA.json", {"sha256": old_hash, "objects": old_schema})
    require(old_hash == OLD_ORACLE, "old sixteen migrations must reproduce original oracle first")
    capability = seed_normal_history(old)
    baseline = federation_image(old)
    require(len(baseline["events"]) == 1024, "complete ordinary history")
    integrity(old)
    old.close()

    for filename in ("upgrade_17.sqlite3", "rollback_16.sqlite3", "extension_16.sqlite3"):
        destination = out / filename
        require(not destination.exists(), "fresh isolated branch")
        shutil.copyfile(original_path, destination)
        destination.chmod(0o600)

    upgrade = connect(out / "upgrade_17.sqlite3")
    apply_script(upgrade, proposed)
    new_hash, new_schema = identity(upgrade, spec)
    require(federation_image(upgrade) == baseline, "migration preserves all twelve fields and heads")
    changed = [
        before["name"] for before, after in zip(old_schema, new_schema)
        if before != after
    ]
    require(set(changed) == {"memory_federation_events", "memory_federation_heads"},
            "only the two table definitions may change")
    integrity(upgrade)

    # An ordinary row cannot consume the terminal-only slot.
    try:
        upgrade.execute(
            "INSERT INTO memory_federation_events SELECT capability_id,revision+1,generation+1,"
            "owner_agent_id,consumer_agent_id,scope_kind,owner_workspace_sha256,"
            "consumer_workspace_sha256,action,effective_at_unix_seconds,"
            "expires_at_unix_seconds,recorded_at_unix_seconds "
            "FROM memory_federation_events WHERE capability_id=? AND revision=1024",
            (capability,),
        )
    except sqlite3.IntegrityError as error:
        rejected_grant = str(error)
    else:
        raise RuntimeError("ordinary grant entered terminal slot")
    require(federation_image(upgrade) == baseline, "rejected grant preserves records")
    upgrade.execute("BEGIN IMMEDIATE")
    try:
        upgrade.execute(
            "INSERT INTO memory_federation_events SELECT capability_id,revision+1,generation,"
            "owner_agent_id,consumer_agent_id,scope_kind,owner_workspace_sha256,"
            "consumer_workspace_sha256,'revoke',10241,expires_at_unix_seconds,"
            "recorded_at_unix_seconds FROM memory_federation_events "
            "WHERE capability_id=? AND revision=1024", (capability,),
        )
        advanced = upgrade.execute(
            "UPDATE memory_federation_heads SET revision=1025 "
            "WHERE capability_id=? AND revision=1024", (capability,),
        )
        require(advanced.rowcount == 1, "one terminal head transition")
        upgrade.commit()
    except BaseException:
        upgrade.rollback()
        raise
    terminal = federation_image(upgrade)
    require(terminal["events"][:-1] == baseline["events"], "existing history retained")
    require(terminal["events"][-1][1:3] == (1025, 1024), "terminal revision and same generation")
    require(terminal["events"][-1][8] == "revoke", "terminal action")
    require(terminal["heads"] == [(capability, 1025)], "terminal head")
    integrity(upgrade)
    upgrade.close()
    reopened = connect(out / "upgrade_17.sqlite3")
    require(identity(reopened, spec) == (new_hash, new_schema), "SQLite reopen schema identity")
    require(federation_image(reopened) == terminal, "SQLite reopen terminal history")
    integrity(reopened)
    reopened.close()

    rollback = connect(out / "rollback_16.sqlite3")
    before_rollback = schema_image(rollback)
    rollback.executescript("BEGIN IMMEDIATE;\n" + proposed)
    require(rollback.in_transaction, "DDL remains in the caller transaction")
    require(identity(rollback, spec)[0] == new_hash, "candidate schema before rollback")
    rollback.rollback()
    require(schema_image(rollback) == before_rollback, "rollback restores exact schema")
    require(federation_image(rollback) == baseline, "rollback restores complete records")
    require(identity(rollback, spec)[0] == OLD_ORACLE, "rollback restores original oracle")
    integrity(rollback)
    rollback.close()

    extension = connect(out / "extension_16.sqlite3")
    apply_script(extension,
                 "CREATE INDEX federation_local_extension ON memory_federation_events(generation);"
                 "CREATE TRIGGER federation_local_observation AFTER INSERT ON memory_federation_heads "
                 "BEGIN SELECT 1; END;")
    before_extension = schema_image(extension)
    try:
        apply_script(extension, proposed)
    except sqlite3.IntegrityError as error:
        extension_error = str(error)
    else:
        raise RuntimeError("custom attached objects were not protected by the guard")
    require(schema_image(extension) == before_extension, "guard rollback preserves custom schema")
    require(federation_image(extension) == baseline, "guard rollback preserves records")
    require(identity(extension, spec)[0] == OLD_ORACLE, "guard preserves required oracle")
    require(extension.execute("SELECT name FROM sqlite_temp_schema").fetchall() == [],
            "guard rollback leaves no temporary object")
    integrity(extension)
    extension.close()

    for item in [spec_input["source"], spec_input["oracle_spec"],
                 spec_input["forward_migration"], *migrations]:
        checked_read(item)
    write_json(out, "CANDIDATE_SCHEMA.json", {"sha256": new_hash, "objects": new_schema})
    write_json(out, "NORMAL_HISTORY.json", {"before": baseline, "after": terminal})
    result = {
        "schema": "hepta.federation-terminal.schema-probe.result.v1",
        "schema_probe_complete": True,
        "old_oracle_reproduced": old_hash,
        "candidate_oracle_sha256": new_hash,
        "changed_required_objects": changed,
        "original_event_count": 1024,
        "terminal_event_count": 1025,
        "rejected_grant": rejected_grant,
        "extension_guard_error": extension_error,
        "migration_records_preserved": True,
        "rollback_schema_and_records_preserved": True,
        "extension_schema_and_records_preserved": True,
        "sqlite_reopen_verified": True,
        "input_postimages_verified": True,
        "sqlite_version": sqlite3.sqlite_version,
        "checks": CHECKS,
        "cpu_seconds": time.process_time() - START_CPU,
        "wall_seconds": time.monotonic() - START_WALL,
        "production_gate": "PENDING_ORACLE_INTEGRATION_AND_RUST_SQLX_CI",
        "rust_sqlx_test_executed": False,
        "source_ref": SOURCE_REF,
    }
    result_pin = write_json(out, "RESULT.json", result)
    signal.alarm(0)
    print(json.dumps({"schema_probe_complete": True, "result": result_pin,
                      "candidate_oracle_sha256": new_hash}, sort_keys=True))


if __name__ == "__main__":
    main()
