"""Read retained owner evidence without importing the implementation or generating data."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3

import numpy as np


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def read(path, expected=None):
    if expected is not None:
        require(sha(path) == expected, "external artifact pin differs: " + str(path))
    return json.loads(path.read_text())


def files(root, records):
    names = [row["path"] for row in records]
    require(len(names) == len(set(names)), "duplicated artifact names")
    for row in records:
        path = (root / row["path"]).resolve()
        require(path.is_relative_to(root.resolve()), "artifact escapes evidence directory")
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "artifact bytes differ")


def partition_id(part):
    blob = bytearray(b"hepta.cell.state-partition.v1\0")
    for name in ("principal_id", "agent_id", "cell_id", "run_id"):
        value = part[name].encode()
        blob.extend(len(value).to_bytes(4, "big"))
        blob.extend(value)
    return hashlib.sha256(blob).hexdigest()


def scores(logits, labels):
    labels = labels.astype(np.float64)
    margin = logits[:, 1] - logits[:, 0]
    prob = np.exp(-np.logaddexp(0.0, -margin))
    return {
        "nll": float(np.mean(np.logaddexp(0.0, (1 - 2 * labels) * margin))),
        "brier": float(np.mean((prob - labels) ** 2)),
        "error": float(np.mean((margin > 0) != labels)),
    }


def review(root, frozen, pins):
    names = ("INDEX", "EVALUATION", "ADMISSION", "COLD_REQUESTS")
    index, evaluation, admission, cold = [read(root / (name + ".json"), pin) for name, pin in zip(names, pins)]
    protocol = read(root / "PROTOCOL.json", index["protocol_sha256"])
    source = read(root / "SOURCE.json", index["source_manifest_sha256"])
    for name, expected in source.items():
        path = (frozen / name).resolve()
        require(path.is_relative_to(frozen.resolve()) and sha(path) == expected, "frozen source changed")
    files(root, index["files"])
    files(root, evaluation["files"])
    require(index["new_labels_generated"] is False, "prepare exposed admission labels")
    require(evaluation["index_sha256"] == pins[0] and admission["index_sha256"] == pins[0]
            and cold["index_sha256"] == pins[0], "stage index links differ")
    require(admission["evaluation_sha256"] == pins[1] and cold["admission_sha256"] == pins[2], "stage pins differ")
    require(evaluation["evaluation_profile"] == index["evaluation_profile"]
            and evaluation["dataset_digest"] == index["dataset_digest"], "evaluation scope differs")
    profiles = index["profiles"]
    require(set(profiles) == {"source", "candidate", "uniform"}, "profile set differs")
    require(profiles["source"]["alpha"] == 1.0 and profiles["uniform"]["alpha"] == 0.0, "endpoint profiles differ")
    alpha = profiles["candidate"]["alpha"]
    require(type(alpha) is float and 0 <= alpha <= 1, "candidate alpha differs")
    require(index["composition"]["source_identities"] == index["source"]["model"]["identities"], "source identities differ")
    require(evaluation["source_identity"] == profiles["source"]["identity"]
            and evaluation["candidate_identities"] == {name: profiles[name]["identity"] for name in ("candidate", "uniform")}, "evaluation identities differ")
    spec = protocol[index["mode"]]
    expected_panels = {(t, f) for t in spec["tasks"] for f in spec["families"]}
    observed_panels = {(row["task"], row["family"]) for row in evaluation["panels"]}
    require(expected_panels == observed_panels and len(evaluation["panels"]) == len(expected_panels), "panel set differs")
    total_rows, max_score_error = 0, 0.0
    losses = {name: [] for name in profiles}
    for row in evaluation["panels"]:
        with np.load(root / "evaluation-data" / f"task{row['task']}-family{row['family']}.npz", allow_pickle=False) as data:
            labels = data["labels"]
            require(labels.shape == (spec["rows_per_panel"],) and np.isin(labels, [0, 1]).all(), "released labels differ")
            require(row["rows"] == len(labels), "reported panel size differs")
            total_rows += len(labels)
            for name in profiles:
                logits = data[name]
                require(logits.shape == (len(labels), 2) and np.isfinite(logits).all() and np.all(logits[:, 0] == 0), "profile logits differ")
                actual = scores(logits, labels)
                delta = max(abs(actual[k] - row["scores"][name][k]) for k in actual)
                max_score_error = max(delta, max_score_error)
                require(delta <= 1e-12, "reported proper score differs")
                losses[name].append(actual["nll"])
            require(np.allclose(data["candidate"], alpha * data["source"], rtol=1e-12, atol=1e-12), "candidate readout changed its frozen source")
            require(np.array_equal(data["uniform"], np.zeros_like(data["uniform"])), "uniform is not uniform")
    means = {name: float(np.mean(values)) for name, values in losses.items()}
    expected_decisions = {}
    for name in ("candidate", "uniform"):
        flags = [a <= b and a <= float(np.log(2)) - protocol["admission"]["per_panel_better_than_uniform_by"]
                 for a, b in zip(losses[name], losses["source"])]
        expected_decisions[name] = all(flags) and means[name] <= means["source"] - protocol["admission"]["mean_improvement_over_source_at_least"]
        require(evaluation["decisions"][name]["accepted"] is expected_decisions[name], "fixed admission gate differs")
    require(evaluation["new_labels_generated"] == total_rows, "new label count differs")
    require(not evaluation["raw_old_guard_inherited"] and evaluation["no_alpha_fit_or_fallback"], "old guard was reused")
    accepted = expected_decisions["candidate"]
    require(admission["accepted"] is accepted and admission["status"] == ("ADOPTED" if accepted else "HOLD"), "owner outcome differs")
    require(admission["qualification"] == {"source_identity": profiles["source"]["identity"], "candidate_identity": profiles["candidate"]["identity"], "evaluation_digest": pins[1]}, "exact Qualification differs")
    return finish(root, protocol, index, evaluation, admission, cold, pins, total_rows, accepted, means, max_score_error)


def finish(root, protocol, index, evaluation, admission, cold, pins, total_rows, accepted, means, max_score_error):
    profiles = index["profiles"]
    expected_profile = profiles["candidate"] if accepted else profiles["source"]
    observations = read(root / "OBSERVATIONS.json")
    expected_obs = {(partition_id(row["partition"]), row["request"]) for row in observations}
    require(index["dataset_digest"] == identity({"role": "unlabelled-admission-inputs", "observations": observations,
                                               "fixed_alpha_origin": index["source"]["origin"]}), "dataset receipt binding differs")
    expected_rejections = {"missing-independent-host-admission", "unrelated-evaluation-digest",
                           "uniform-fails-independent-gate", "same-step-different-input", "loader-substitutes-candidate-for-old"}
    if not accepted:
        expected_rejections.add("fixed-candidate-held")
    require({r["case"] for r in admission["rejections"]} == expected_rejections, "rejection cases differ")
    for record in admission["rejections"]:
        require(read(root / "rejections" / (record["case"] + ".json")) == record, "individual rejection record differs")
        require(record["before_state_digest"] == record["after_state_digest"]
                and record["source_costs_before"] == record["source_costs_after"], "rejection changed state or model costs")
    retries = [(admission["warm_replay"], admission["warm_receipt"])]
    retries.extend((cold["replays"][name], cold["receipts"][name]) for name in ("old", "new"))
    for retry, original in retries:
        require(retry["receipt"] == original and retry["before_state_digest"] == retry["after_state_digest"]
                and retry["source_costs_before"] == retry["source_costs_after"], "exact replay differs")
    require(cold["status"] == "PASS" and cold["admission_status"] == admission["status"], "cold outcome differs")
    db_path = root / "owner.sqlite"
    wal = root / "owner.sqlite-wal"
    require(not wal.exists() or wal.stat().st_size == 0, "owner is not closed for immutable inspection")
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.row_factory = sqlite3.Row
        require(db.execute("PRAGMA quick_check").fetchone()[0] == "ok", "retained SQLite is incomplete")
        plan = db.execute("SELECT * FROM population_plan WHERE singleton=1").fetchone()
        require(json.loads(plan["record"]) == index["population"] and plan["digest"] == identity(index["population"]), "retained plan differs")
        current = {r["cell_id"]: r for r in db.execute("SELECT * FROM population_current")}
        require(len(current) == 7, "population is not the declared seven-cell scaffold")
        for spec in index["population"]["cells"]:
            row = current[spec["cell_id"]]
            wanted = expected_profile["identity"] if spec["cell_id"] == protocol["cell_id"] else spec["initial_identity"]
            require(identity(json.loads(row["identity"])) == wanted, "active population version differs")
            require(row["epoch"] == (int(accepted) if spec["cell_id"] == protocol["cell_id"] else 0), "active epoch differs")
        intents = {(r["partition"], r["request"]): r for r in db.execute("SELECT * FROM intents")}
        for record in observations:
            key = partition_id(record["partition"]), record["request"]
            intent = intents[key]
            payload, receipt = json.loads(intent["payload"]), json.loads(intent["receipt"])
            require(identity(payload) == record["payload_digest"] and identity(receipt) == record["receipt_digest"], "source input intent differs")
            require(receipt["identity_digest"] == profiles["source"]["identity"] and receipt["population"]["logical_epoch"] == 0, "original observation version differs")
            with np.load(root / record["file"], allow_pickle=False) as stored:
                require(set(stored.files) == {"episodes"} and np.array_equal(stored["episodes"], payload["inputs"]), "prepared input was labelled or changed")
        consumed = {tuple(r) for r in db.execute("SELECT partition,request FROM population_consumed")}
        require(consumed == (expected_obs if accepted else set()), "owner consumed a different observation set")
        require(admission["consumed_observations"] == len(consumed)
                and admission["consumed_observation_keys"] == [list(r) for r in sorted(consumed)], "consumption receipt differs")
        session_parts = {}
        for name, wanted in (("old", profiles["source"]), ("new", expected_profile)):
            snapshot = admission[name + "_request"]
            row = db.execute("SELECT * FROM population_sessions WHERE request=?", (snapshot["request_id"],)).fetchone()
            record = json.loads(row["record"])
            require(record == {k: v for k, v in snapshot.items() if k != "session_digest"}
                    and row["digest"] == snapshot["session_digest"] == identity(record), "retained request snapshot differs")
            binding = snapshot["bindings"][protocol["cell_id"]]
            require(binding["identity_digest"] == wanted["identity"] == identity(binding["identity"])
                    and binding["bundle"] == wanted["bundle"], "request did not retain the exact alpha/source bundle")
            part = partition_id(binding["partition"])
            session_parts[name] = part
            active = db.execute("SELECT * FROM cells WHERE partition=?", (part,)).fetchone()
            state = json.loads(active["state"])
            require(state == cold["after_states"][name] and active["generation"] == 0, "request state was reset or substituted")
            require(state["steps"] == (2 if name == "old" else 1)
                    and state["observations"] == (4 if name == "old" else 2), "cold request did not advance once")
            receipt = json.loads(intents[(part, "cold")]["receipt"])
            require(receipt == cold["receipts"][name] and receipt["identity_digest"] == wanted["identity"]
                    and receipt["state_digest"] == identity(state), "cold receipt is not retained by the owner")
        require(json.loads(intents[(session_parts["old"], "warm")]["receipt"]) == admission["warm_receipt"], "warm receipt is not retained")
        require(set(intents) == expected_obs | {(session_parts["old"], "warm"), (session_parts["old"], "cold"), (session_parts["new"], "cold")}, "extra, duplicate or missing owner intents")
        require(db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0] == len(intents), "replay or rejection created an extra attempt")
        for intent in intents.values():
            receipt, payload = json.loads(intent["receipt"]), json.loads(intent["payload"])
            require(intent["status"] == receipt["status"] == "committed" and receipt["state_applied"] is True,
                    "owner step did not commit its state")
            require(receipt["work_units"] == 245 * len(payload["inputs"]), "semantic byte/slot work units differ")
        for cell in db.execute("SELECT * FROM cells"):
            spent = sum(json.loads(r["receipt"])["work_units"] for (part, _), r in intents.items() if part == cell["partition"])
            require(cell["remaining"] == 100000000 - spent, "owner work balance differs")
    return final_checks(root, protocol, index, evaluation, admission, cold, pins, total_rows, accepted, means, max_score_error)


def final_checks(root, protocol, index, evaluation, admission, cold, pins, total_rows, accepted, means, max_score_error):
    stages = [index, evaluation, admission, cold]
    expected = [(total_rows, len(evaluation["panels"])), (3 * total_rows, 3 * len(evaluation["panels"])), (2, 1), (4, 2)]
    dense_mac, calls, times, pids = 0, 0, [], []
    for record, (n, batches) in zip(stages, expected):
        costs = record["source_forward_costs"]
        require(costs == {"source_rows": n, "source_forward_calls": 2 * batches, "source_dense_mac": 1264 * n}, "source execution costs differ")
        require(record["completed_readout_dense_mac"] == 2 * n, "completed local readout MAC differs")
        dense_mac += costs["source_dense_mac"] + record["completed_readout_dense_mac"]
        calls += costs["source_forward_calls"]
        timing = record["timing"]
        start, end = timing["start"], timing["end"]
        require(start["pid"] == end["pid"] and start["thread_id"] == end["thread_id"], "stage clock identity differs")
        delta = (end["perf_counter_ns"] - start["perf_counter_ns"]) / 1e9
        require(delta >= 0 and abs(delta - timing["wall_seconds"]) < 1e-12, "stage wall timing differs")
        require(end["process_time_ns"] >= start["process_time_ns"] and end["thread_time_ns"] >= start["thread_time_ns"], "negative CPU clock")
        times.append(timing)
        pids.append(start["pid"])
    freeze_path = root.parent / "ROOT_SOURCE_FREEZE.json"
    require(sha(freeze_path) == "c74ca05440c730a1685a159d7589a9d7cd649375527da8a479d8f1c19bcd7451", "root source freeze pin differs")
    launches = []
    wanted_inputs = [dict(index_sha256=None, evaluation_sha256=None, admission_sha256=None),
                     dict(index_sha256=pins[0], evaluation_sha256=None, admission_sha256=None),
                     dict(index_sha256=pins[0], evaluation_sha256=pins[1], admission_sha256=None),
                     dict(index_sha256=pins[0], evaluation_sha256=None, admission_sha256=pins[2])]
    for i, stage in enumerate(("prepare", "evaluate", "admit", "cold")):
        folder = root.parent / "launches" / f"{index['mode']}-{stage}-v1"
        launch = read(folder / "LAUNCH.json")
        require(launch["stage"] == stage and launch["mode"] == index["mode"]
                and launch["exit_code"] == 0 and launch["timed_out"] is False, "stage process did not complete")
        require(launch["external_inputs"] == wanted_inputs[i] and launch["result_sha256"] == pins[i], "launch pins differ")
        require(launch["source_manifest_sha256"] == sha(freeze_path) and launch["source_unchanged_after"], "launch source pin differs")
        require(launch["child_pid"] == pids[i] and launch["wall_seconds"] >= times[i]["wall_seconds"], "inner and outer execution clocks differ")
        require(sha(folder / "stdout.log") == launch["stdout_sha256"]
                and sha(folder / "stderr.log") == launch["stderr_sha256"], "launch logs differ")
        require(launch["argv"][3] == stage and launch["argv"][launch["argv"].index("--output") + 1] == str(root), "actual process argv differs")
        launches.append(launch)
    require(all(datetime.fromisoformat(a["ended_utc"]) <= datetime.fromisoformat(b["started_utc"])
                for a, b in zip(launches, launches[1:])), "outer stage ordering differs")
    if index["mode"] == "fixture":
        require(index["profiles"]["candidate"]["alpha"] == protocol["fixture"]["candidate_alpha"], "fixture alpha was refitted")
    else:
        spec = protocol["import"]
        require(spec["logical_release_clock"] >= spec["batch"] + index["source"]["base"]["feedback_delay_batches"], "import feedback was opened early")
        require(index["source"]["origin"]["alpha_fitted"] is False and index["source"]["origin"]["confirmation_opened"] is False, "old profile origin scope differs")
    require(cold["before_states"]["old"]["steps"] == 1 and cold["before_states"]["new"]["steps"] == 0, "old warm state was lost before cold load")
    return {"status": "PASS", "mode": index["mode"], "accepted": accepted, "mean_nll": means,
            "candidate_alpha": index["profiles"]["candidate"]["alpha"], "panels": evaluation["panels"],
            "released_rows": total_rows, "max_score_recompute_error": max_score_error,
            "source_operator_calls": calls, "completed_dense_mac": dense_mac,
            "stage_pids": pids, "stage_wall_seconds": [t["wall_seconds"] for t in times],
            "outer_stage_wall_seconds": [r["wall_seconds"] for r in launches],
            "cold_process_evidence": "four separate retained subprocess argv/launch/exit/log records plus restored nonzero old state; namespace-local PIDs may repeat",
            "exact_replays_verified": 3, "rejections_verified": len(admission["rejections"]),
            "consumed_observation_batches": admission["consumed_observations"],
            "note": "Read-only evidence review; no implementation import, model call, or new labels. PID checks supplement retained state and outer launch receipts."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--pins", nargs=4, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    require(not args.report.resolve().is_relative_to(args.root.resolve()), "review must not write into retained evidence")
    try:
        result = review(args.root, args.frozen, args.pins)
    except Exception as error:
        result = {"status": "FAIL", "error": f"{type(error).__name__}: {error}"}
    result.update(root=str(args.root), frozen=str(args.frozen), external_pins=args.pins,
                  checker_sha256=sha(Path(__file__)), checker_path=str(Path(__file__)))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
