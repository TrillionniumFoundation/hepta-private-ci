"""Independent stdlib checks; no scientific implementation imports or calls."""

import hashlib
import json
import sqlite3
import struct
from collections import Counter


def require(value, message):
    if not value:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def partition_digest(value):
    names = ("principal_id", "agent_id", "cell_id", "run_id")
    require(set(value) == set(names), "partition fields differ")
    raw = bytearray(b"hepta.cell.state-partition.v1\0")
    for name in names:
        data = value[name].encode()
        raw.extend(len(data).to_bytes(4, "big"))
        raw.extend(data)
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path, pin=None):
    if pin is not None:
        require(sha(path) == pin, "external pin differs: " + str(path))
    return json.loads(path.read_bytes())


def check_files(root, rows):
    require(len({row["path"] for row in rows}) == len(rows), "duplicate sealed path")
    for row in rows:
        path = (root / row["path"]).resolve()
        require(
            root in path.parents
            and path.stat().st_size == row["bytes"]
            and sha(path) == row["sha256"],
            "sealed bytes changed: " + row["path"],
        )


def tables(path):
    require(
        not path.with_name(path.name + "-wal").exists(),
        "snapshot must be self-contained",
    )
    db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    try:
        names = [
            row[0]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        require(
            all(name.replace("_", "").isalnum() for name in names),
            "unexpected table identifier",
        )
        return {
            name: [
                dict(row)
                for row in db.execute(
                    'SELECT rowid AS retained_rowid,* FROM "'
                    + name
                    + '" ORDER BY rowid'
                )
            ]
            for name in names
        }
    finally:
        db.close()


def check_job(case, job, database, traces, source_pins, protocol):
    request = json.loads(job["request"])
    require(
        encoded(request) == job["request"]
        and hashlib.sha256(job["request"].encode()).hexdigest()
        == job["request_sha256"],
        "immutable request changed",
    )
    require(
        "target_partition" not in request,
        "nonsemantic trigger partition entered the request",
    )
    manifest, method, dataset = (
        request["manifest"],
        request["method"],
        request["dataset"],
    )
    current = next(
        row for row in database["population_current"] if row["cell_id"] == "pred"
    )
    require(
        json.loads(current["bundle"]) == request["source"]
        and digest(json.loads(current["identity"]))
        == manifest["source_identity"]
        == request["source_identity"],
        "job source differs from actual unchanged population",
    )
    require(
        method["implementation_sources"]
        == {
            name: source_pins["scripts/hepta_cells/" + name]
            for name in ("native_fit_requests.py", "native_fit_attempts.py")
        }
        and method["runtime_sha256"] == protocol["estimator_runtime_sha256"]
        and method["library_sha256"] == protocol["estimator_library_sha256"],
        "fit used different actual method/library",
    )
    expected_key = digest(
        {
            "schema": request["schema"],
            "source_identity": manifest["source_identity"],
            "source_artifact": manifest["source_artifact"],
            "population_digest": manifest["population_digest"],
            "logical_epoch": manifest["logical_epoch"],
            "manifest_digest": digest(manifest),
            "method_digest": digest(method),
        }
    )
    require(
        expected_key == job["fit_key"]
        and digest(request["source"]) == manifest["source_artifact"]
        and digest(dataset) == manifest["dataset"],
        "semantic fit key/source/dataset differs",
    )
    fits = [
        row for row in database["intents"] if row["request"] == "fit:" + job["fit_key"]
    ]
    require(len(fits) == 1, "semantic batch must have one original owner intent")
    fit = fits[0]
    require(
        partition_digest(request["learner_partition"]) == fit["partition"],
        "semantic request lost its original LEARN partition",
    )
    members = {row["partition"]: row for row in database["population_session_members"]}
    sessions = {
        row["request"]: json.loads(row["record"])
        for row in database["population_sessions"]
    }
    originals = {(row["partition"], row["request"]): row for row in database["intents"]}
    observations = []
    for reference in manifest["rows"]:
        old = originals[(reference["partition"], reference["request"])]
        require(
            old["status"] == "committed"
            and old["retained_rowid"] < fit["retained_rowid"],
            "fit precedes its committed observation",
        )
        for field in ("payload", "receipt"):
            require(
                hashlib.sha256(old[field].encode()).hexdigest()
                == reference[field + "_sha256"],
                "original observation bytes differ",
            )
        payload, receipt = json.loads(old["payload"]), json.loads(old["receipt"])
        session = sessions[members[old["partition"]]["request"]]
        require(
            session["population_digest"] == manifest["population_digest"],
            "manifest population differs",
        )
        row = session["payload"]["external_observations"]["rows"][
            payload["event"]["cursor"]
        ]
        require(
            payload["event"]["values"] == [v / 4096 for v in row["U"]]
            and receipt["output"]["step_ticks_q8"] == row["T"]
            and receipt["identity_digest"] == manifest["source_identity"],
            "fit lost owner input binding",
        )
        observations.append([*row["H"], *row["Z"], row["T"], *row["U"]])
    expected_set = sorted(
        (row["partition"], row["request"])
        for row in database["intents"]
        if row["retained_rowid"] < fit["retained_rowid"]
        and row["status"] == "committed"
        and members.get(row["partition"], {}).get("cell_id") == "pred"
    )
    require(
        [(r["partition"], r["request"]) for r in manifest["rows"]] == expected_set
        and observations == dataset["observations"]
        and digest(manifest["rows"]) == dataset["references_digest"],
        "original unused frontier differs",
    )
    if job["reply"] is None:
        require(
            case == "unknown"
            and job["operation"] is None
            and fit["status"] == "pending"
            and fit["receipt"] is None
            and not traces.get("fit:" + job["fit_key"]),
            "unknown fit was silently completed/repeated",
        )
        return None
    budget = json.loads(fit["budget"])
    operation = digest(
        [
            fit["partition"],
            fit["request"],
            digest(json.loads(fit["identity"])),
            "hia:native-parameter-fit",
            digest(method),
            {"fit_key": job["fit_key"]},
            fit["generation"],
            budget["max_work_units"],
            budget["max_elapsed_ms"],
            json.loads(fit["view"]),
        ]
    )
    require(
        job["operation"] == operation
        and hashlib.sha256(job["reply"].encode()).hexdigest() == job["reply_sha256"],
        "original operation/reply changed",
    )
    reply, receipt = json.loads(job["reply"]), json.loads(fit["receipt"])
    require(
        receipt["output"] == reply["output"]
        and receipt["work_units"] == reply["work_units"] == len(observations)
        and reply["output"]["qualification"] is None,
        "fit receipt invented qualification/work",
    )
    native = reply["output"]["native_result"]
    require(
        native["status"] == native["after"]["status"]
        and reply["output"]["fit_key"] == job["fit_key"]
        and reply["output"]["source_identity"] == manifest["source_identity"]
        and reply["output"]["observation_manifest_digest"] == digest(manifest)
        and reply["output"]["method_digest"] == digest(method),
        "retained reply identity or native status differs",
    )
    require(
        traces["fit:" + job["fit_key"]] == [native["before"], native["after"]],
        "reply is not the one original native call",
    )
    require(
        bytes.fromhex(native["before"]["buffers_hex"][0])
        == b"".join(struct.pack("<iiiiHhh", *row) for row in observations),
        "native inputs differ from owner manifest",
    )
    require(
        bytes.fromhex(native["before"]["buffers_hex"][2])
        == struct.pack(
            "<QHhI",
            len(observations),
            request["source"]["lambda_q8"],
            request["source"]["omega_q8"],
            1,
        ),
        "native prior or ABI differs",
    )
    require(
        native["before"]["guards_hex"] == native["after"]["guards_hex"]
        and all(
            native["before"]["buffers_hex"][i] == native["after"]["buffers_hex"][i]
            for i in (0, 2)
        ),
        "native guard/input bytes changed",
    )
    if native["status"] == 0:
        require(
            all(row[4] == 0 or row[2] == row[3] == 0 for row in observations)
            and native["before"]["buffers_hex"] == native["after"]["buffers_hex"],
            "zero-information pre-fold return differs",
        )
    return receipt


def check_replays(case, warm, cold, saved_warm, saved_cold, receipts):
    warm_replays = saved_warm["same_batch_replays"]
    require(
        Counter(row["receipt"]["output"]["fit_key"] for row in warm_replays)
        == Counter({key: 2 for key in receipts}),
        "warm replay omitted or duplicated a completed job",
    )
    require(
        Counter(row["key"] for row in saved_cold["replays"])
        == Counter({key: 1 for key in receipts}),
        "cold replay omitted or duplicated a completed job",
    )
    require(
        Counter(row["key"] for row in saved_warm["completed"])
        == Counter({key: 1 for key in receipts}),
        "saved completion list differs from actual jobs",
    )
    sessions = {
        row["request"]: json.loads(row["record"]) for row in warm["population_sessions"]
    }
    cells = {row["partition"]: row for row in warm["cells"]}
    jobs = {
        row["fit_key"]: json.loads(row["request"])
        for row in warm["native_fit_requests"]
    }
    for key, receipt in receipts.items():
        require(receipt["work_units"] in (64, 65), "unexpected original frontier size")
        request = (
            "training-observations"
            if receipt["work_units"] == 64
            else "new-observation"
        )
        session_target = sessions[request]["bindings"]["pred"]["partition"]
        management = dict(
            jobs[key]["learner_partition"], cell_id="pred", run_id="management"
        )
        actual = [
            row["target_partition"]
            for row in warm_replays
            if row["receipt"]["output"]["fit_key"] == key
        ]
        require(
            Counter(map(encoded, actual))
            == Counter(map(encoded, (management, session_target))),
            "same-batch replay did not cover both legal original trigger partitions",
        )
        for target in actual:
            require(
                digest(json.loads(cells[partition_digest(target)]["identity"]))
                == jobs[key]["source_identity"],
                "replay trigger was not the original source",
            )
    if case == "unknown":
        pending = [row for row in warm["intents"] if row["status"] == "pending"]
        require(
            len(pending) == 1, "unknown case must retain one original pending intent"
        )
        extra = cold["attempts"][-1]
        require(
            extra["partition"] == pending[0]["partition"]
            and extra["request"] == pending[0]["request"]
            and extra["phase"] == "readback"
            and extra["outcome"] == "outcome_unknown"
            and extra["elapsed_ns"] is None
            and extra["work_units"] is None
            and type(extra["readback_elapsed_ns"]) is int
            and extra["readback_elapsed_ns"] >= 0,
            "cold readback does not bind the unique original pending request",
        )


def check_process(root, filename, pin, index, stage, source_pin, identity, warm_pin):
    record = read(root / filename, pin)
    require(
        record["status"] == "PASS"
        and record["source_and_inputs_unchanged"] is True
        and record["stage"] == stage
        and record["source_pin"] == source_pin
        and record["warm_pin"] == warm_pin,
        "final producer process/source postcheck did not pass",
    )
    require(
        record["process_identity_before"]
        == record["process_identity_after"]
        == identity,
        "final producer lifetime identity differs from the sealed stage",
    )
    require(
        record["result"] == {"status": "PASS", "costs": index["costs"]}
        and record["wall_ns"] >= index["costs"]["wall_ns"]
        and record["cpu_ns"] >= index["costs"]["cpu_ns"],
        "whole-process and sealed-stage costs differ",
    )
    return record
