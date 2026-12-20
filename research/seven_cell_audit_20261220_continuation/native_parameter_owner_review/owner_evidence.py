"""Read owner evidence without importing implementation or calling HIA."""

import hashlib
import json
import sqlite3
from pathlib import Path


def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def pinned(path, expected):
    require(sha(path) == expected, "external pin: " + str(path))
    return read(path)


def verify_files(root, entries):
    for row in entries:
        path = (root / row["path"]).resolve()
        require(
            path.is_relative_to(root)
            and path.stat().st_size == row["bytes"]
            and sha(path) == row["sha256"],
            "sealed file: " + str(path),
        )


def partition_digest(value):
    raw = bytearray(b"hepta.cell.state-partition.v1\0")
    for name in ("principal_id", "agent_id", "cell_id", "run_id"):
        text = value[name].encode()
        raw.extend(len(text).to_bytes(4, "big"))
        raw.extend(text)
    return hashlib.sha256(raw).hexdigest()


def parameter_identity(path, expected):
    raw, value = path.read_bytes(), read(path)
    require(
        raw == canonical(value).encode() and sha(path) == expected["sha256"],
        "canonical parameter artifact",
    )
    exclude = {
        "schema",
        "artifact_id",
        "generation",
        "lambda_q8",
        "omega_q8",
        "lineage",
    }
    configuration = {key: item for key, item in value.items() if key not in exclude}
    configuration["schema"] = "hepta.native-temporal-parameter-profile.v1"
    identity = {
        "implementation": "hepta.native-temporal-param-be.v1",
        "bundle_digest": sha(path),
        "effectful": False,
        "configuration_digest": digest(configuration),
    }
    require(digest(identity) == expected["identity"], "actual parameter identity")
    require(
        expected["coefficients_q8"] == [value["lambda_q8"], value["omega_q8"]],
        "parameter coordinates",
    )
    return value, identity


def database(path):
    require(
        not Path(str(path) + "-wal").exists(),
        "review requires closed standalone SQLite",
    )
    db = sqlite3.connect("file:" + str(path) + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    tables = (
        "cells",
        "intents",
        "attempts",
        "history",
        "checkpoints",
        "population_current",
        "population_partitions",
        "population_consumed",
        "population_sessions",
        "population_session_members",
    )
    try:
        require(
            db.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
            "SQLite integrity",
        )
        return {
            name: [
                dict(row) for row in db.execute(f"SELECT * FROM {name} ORDER BY rowid")
            ]
            for name in tables
        }
    finally:
        db.close()


def session_record(snapshot, name):
    matches = [row for row in snapshot["population_sessions"] if row["request"] == name]
    require(len(matches) == 1, "unique retained session")
    saved = matches[0]
    record = json.loads(saved["record"])
    require(
        canonical(record) == saved["record"] and digest(record) == saved["digest"],
        "retained session bytes",
    )
    expected_fingerprint = digest(
        [
            "hepta.population-request.v1",
            record["population_digest"],
            name,
            record["payload"],
            record["retrieval_views"],
        ]
    )
    require(saved["fingerprint"] == expected_fingerprint, "session request fingerprint")
    return dict(record, session_digest=saved["digest"])


def intents(snapshot):
    found = {}
    for row in snapshot["intents"]:
        require(row["status"] == "committed", "no unresolved pending evidence")
        identity, payload, receipt = (
            json.loads(row[key]) for key in ("identity", "payload", "receipt")
        )
        require(
            all(
                canonical(json.loads(row[key])) == row[key]
                for key in ("identity", "payload", "receipt")
            ),
            "canonical original intent bytes",
        )
        require(
            receipt["status"] == "committed"
            and receipt["state_applied"] is True
            and receipt["identity_digest"] == digest(identity),
            "committed source receipt",
        )
        fingerprint = digest(
            [
                digest(identity),
                row["generation"],
                row["payload"],
                row["view"],
                row["budget"],
            ]
        )
        require(fingerprint == row["fingerprint"], "original step fingerprint")
        require(
            receipt["request_id"] == row["request"]
            and receipt["partition_digest"] == row["partition"]
            and receipt["epoch"] == row["generation"],
            "original step names",
        )
        require(
            receipt["work_units"] == 1
            and receipt["output"]["cost"]["native_calls"] == 1,
            "one real native step per committed record",
        )
        found[(row["partition"], row["request"])] = (row, payload, receipt)
    require(
        len(found) == len(snapshot["intents"]) == len(snapshot["attempts"]),
        "only actual steps, no retry re-execution",
    )
    return found
