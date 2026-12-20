"""Independent JSON/SQLite HOLD evidence checks; no scientific code imports."""

import hashlib
import json
import sqlite3

import numpy as np


def check(condition, reason):
    if not condition:
        raise AssertionError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def read(path, expected=None):
    if expected is not None:
        check(sha(path) == expected, "external pin mismatch: " + str(path))
    return json.loads(path.read_text())


def partition(value):
    raw = bytearray(b"hepta.cell.state-partition.v1\0")
    for name in ("principal_id", "agent_id", "cell_id", "run_id"):
        encoded = value[name].encode()
        raw.extend(len(encoded).to_bytes(4, "big"))
        raw.extend(encoded)
    return hashlib.sha256(raw).hexdigest()


def retained_files(root, rows):
    check(len(rows) == len({row["path"] for row in rows}), "duplicate files")
    for row in rows:
        path = (root / row["path"]).resolve()
        check(path.is_relative_to(root), "artifact outside evidence directory")
        check(path.stat().st_size == row["bytes"], "artifact byte size differs")
        check(sha(path) == row["sha256"], "artifact bytes changed")


def owner_state(root, p, index, admission, cold):
    source = index["profiles"]["source"]
    rejected_ids = {index["profiles"][k]["identity"] for k in ("candidate", "uniform")}
    observations = read(root / "OBSERVATIONS.json")
    check(
        admission["old_request"] == read(root / "BEFORE_REQUEST.json"),
        "old version vector changed",
    )
    check(
        admission["new_request"]["payload"] == admission["old_request"]["payload"],
        "new request input differs",
    )
    originals = {(partition(row["partition"]), row["request"]) for row in observations}
    listed = [list(row) for row in sorted(originals)]
    check(len(observations) == len(originals) == 2, "original observation set differs")
    for name in (
        "unused_source_observations_before",
        "unused_source_observations_after_transition",
    ):
        check(admission[name] == listed, "HOLD lost original unused observations")
    version = {
        "identity": source["identity"],
        "logical_epoch": 0,
        "training_generation": 0,
    }
    check(
        admission["version_before"]
        == admission["version_after"]
        == cold["active_version"]
        == version,
        "version changed",
    )
    expected_dataset = {
        "role": "unlabelled-admission-inputs",
        "observations": observations,
        "fixed_alpha_origin": index["source"]["origin"],
    }
    check(
        index["dataset_digest"] == digest(expected_dataset), "dataset binding differs"
    )
    path, wal = root / "owner.sqlite", root / "owner.sqlite-wal"
    check(
        not wal.exists() or wal.stat().st_size == 0,
        "close owner before immutable review",
    )
    before = sha(path)
    with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.row_factory = sqlite3.Row
        check(
            db.execute("PRAGMA quick_check").fetchone()[0] == "ok", "SQLite incomplete"
        )
        plan = db.execute("SELECT * FROM population_plan WHERE singleton=1").fetchone()
        check(
            json.loads(plan["record"]) == index["population"], "population plan differs"
        )
        check(plan["digest"] == digest(index["population"]), "plan digest differs")
        current = {
            r["cell_id"]: r for r in db.execute("SELECT * FROM population_current")
        }
        check(len(current) == 7, "seven-cell scaffold differs")
        for spec in index["population"]["cells"]:
            row = current[spec["cell_id"]]
            check(row["epoch"] == 0, "logical epoch advanced on HOLD")
            check(
                digest(json.loads(row["identity"])) == spec["initial_identity"],
                "current identity changed",
            )
        check(
            db.execute("SELECT COUNT(*) FROM population_consumed").fetchone()[0] == 0,
            "observations consumed",
        )
        check(
            admission["consumed_observations"] == 0
            and admission["consumed_observation_keys"] == [],
            "consumption receipt differs",
        )
        intents = {
            (r["partition"], r["request"]): r
            for r in db.execute("SELECT * FROM intents")
        }
        for row in observations:
            intent = intents[(partition(row["partition"]), row["request"])]
            payload, receipt = (
                json.loads(intent["payload"]),
                json.loads(intent["receipt"]),
            )
            check(digest(payload) == row["payload_digest"], "input intent changed")
            check(digest(receipt) == row["receipt_digest"], "input receipt changed")
            with np.load(root / row["file"], allow_pickle=False) as data:
                check(set(data.files) == {"episodes"}, "prepared input contains labels")
                check(
                    np.array_equal(data["episodes"], payload["inputs"]),
                    "stored input differs",
                )
        parts = {}
        for name in ("old", "new"):
            snapshot = admission[name + "_request"]
            stored = db.execute(
                "SELECT * FROM population_sessions WHERE request=?",
                (snapshot["request_id"],),
            ).fetchone()
            body = {k: v for k, v in snapshot.items() if k != "session_digest"}
            check(json.loads(stored["record"]) == body, "session record changed")
            check(
                stored["digest"] == snapshot["session_digest"] == digest(body),
                "session digest differs",
            )
            binding = snapshot["bindings"][p["cell_id"]]
            check(
                binding["identity_digest"]
                == source["identity"]
                == digest(binding["identity"]),
                "request is not source",
            )
            check(
                binding["bundle"] == source["bundle"] and binding["logical_epoch"] == 0,
                "pinned version changed",
            )
            part = parts[name] = partition(binding["partition"])
            cell = db.execute(
                "SELECT * FROM cells WHERE partition=?", (part,)
            ).fetchone()
            state = json.loads(cell["state"])
            check(
                cell["generation"] == 0 and state == cold["after_states"][name],
                "cold state reset",
            )
            check(state["steps"] == (2 if name == "old" else 1), "step counter differs")
            check(
                state["observations"] == (4 if name == "old" else 2),
                "sample counter differs",
            )
            check(
                json.loads(intents[(part, "cold")]["receipt"])
                == cold["receipts"][name],
                "cold receipt not retained",
            )
            check(
                json.loads(intents[(part, "cold")]["payload"]) == snapshot["payload"],
                "cold input differs from pinned request",
            )
            check(
                cold["receipts"][name]["state_digest"] == digest(state),
                "cold state digest differs",
            )
        expected = originals | {
            (parts["old"], "warm"),
            (parts["old"], "cold"),
            (parts["new"], "cold"),
        }
        check(
            set(intents) == expected and len(expected) == 5,
            "extra/missing owner intents",
        )
        check(
            db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0] == 5,
            "replay created a new attempt",
        )
        check(
            json.loads(intents[(parts["old"], "warm")]["receipt"])
            == admission["warm_receipt"],
            "warm receipt differs",
        )
        for row in intents.values():
            receipt = json.loads(row["receipt"])
            check(
                row["status"] == receipt["status"] == "committed", "uncommitted intent"
            )
            check(
                receipt["state_applied"] is True
                and receipt["population"]["logical_epoch"] == 0,
                "observation epoch differs",
            )
            check(
                digest(json.loads(row["identity"]))
                == receipt["identity_digest"]
                == source["identity"],
                "owner executed candidate",
            )
        query = (
            "SELECT i.partition,i.request FROM intents i "
            "JOIN population_partitions p ON p.partition=i.partition "
            "LEFT JOIN population_consumed c ON c.partition=i.partition AND c.request=i.request "
            "WHERE p.cell_id=? AND i.status='committed' AND c.request IS NULL"
        )
        unused = {tuple(row) for row in db.execute(query, (p["cell_id"],))}
        check(unused == expected, "actual unused set differs")
        check(
            cold["unused_source_observation_keys"] == [list(r) for r in sorted(unused)],
            "unused receipt differs",
        )
        check(
            cold["original_observations_still_unused"] == listed,
            "original batches disappeared",
        )
        training = db.execute(
            "SELECT * FROM cells WHERE partition=?", (next(iter(originals))[0],)
        ).fetchone()
        state = json.loads(training["state"])
        check(
            training["generation"] == 0 and training["sequence"] == 2,
            "training epoch/sequence changed",
        )
        check(
            state["steps"] == 2 and state["observations"] == 128,
            "training state lost on rejection",
        )
        for cell in db.execute("SELECT * FROM cells"):
            check(cell["generation"] == 0, "a cell generation advanced")
            check(
                digest(json.loads(cell["identity"])) not in rejected_ids,
                "candidate deployed",
            )
        for row in db.execute("SELECT * FROM history"):
            check(
                row["generation"] == 0 and row["identity"] not in rejected_ids,
                "candidate entered history",
            )
    check(sha(path) == before, "review changed SQLite")
    return {
        "sqlite_sha256": before,
        "original_unused_batches": 2,
        "final_unused_batches": 5,
        "consumed_batches": 0,
        "training_steps": 2,
        "training_observations": 128,
    }
