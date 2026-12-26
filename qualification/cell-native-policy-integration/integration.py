"""Run bounded native learning, separate decisions, and durable consumption."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def checksum(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_inventory():
    paths = [HERE / name for name in ("producer.py", "confirm_native.py", "decisions.py", "serve_policy.py",
                                      "integration.py", "checks.py", "PROTOCOL.json", "README.md")]
    paths += [HERE.parent / package / name for package, names in (
        ("cell-system-integration", ["owner_data.py", "cutover.py", "serve.py"]),
        ("cell-policy-evolution", ["policy_owner.py"]),
        ("cell-joint-adoption", ["joint_owner.py", "joint_consumer.py", "source_pin.py"]),
        ("cell-role-identifiability", ["EXECUTION_MANIFEST.json"]),
        ("cell-hia-head-learning", ["native_update.py", "experiment.py", "evidence/run_01/TRAINING_REPORT.json"]),
        ("cell-hia-state-integration", ["hia_state.py"]),
        ("cell-hia-local-credit", ["native_score.py"]),
        ("cell-complementarity", ["models.py", "task.py", "PROTOCOL_MANIFEST.json"])) for name in names]
    return {str(path.relative_to(REPO)): checksum(path) for path in paths}


def verify_source(frozen):
    if (frozen.get("schema") != "hepta.native-policy-integration-source-freeze.v1" or
        frozen.get("files") != source_inventory() or frozen.get("boundary") not in
        ("development-only", "committed-source", "root-reviewed-local-before-result")):
        raise ValueError("source inventory or declared pre-result boundary differs")
    if frozen["boundary"] == "committed-source":
        for path in frozen["files"]:
            raw = subprocess.check_output(["git", "-C", str(REPO), "show", frozen["source_commit"] + ":" + path])
            if hashlib.sha256(raw).hexdigest() != frozen["files"][path]:
                raise ValueError("source freeze differs from its declared commit")
    if frozen["boundary"] == "root-reviewed-local-before-result" and (
        frozen.get("reviewer") != "root" or not frozen.get("review_record")):
        raise ValueError("local formal freeze lacks its explicit review record")
    return frozen


def candidate_inventory(output):
    paths = [Path(output) / name for name in ("PRODUCER_RECEIPTS.json", "TEACHER.json", "RETAINED.json", "POPULATION_INITIAL.json")]
    paths += [path for cell in ("mem", "pred") for path in (Path(output) / ("producer-" + cell)).rglob("*")
              if path.is_file() and "native-cache" not in path.parts]
    return {str(path.relative_to(output)): checksum(path) for path in sorted(paths)}


def verify_candidates(output):
    frozen = json.loads((Path(output) / "CANDIDATES_FROZEN.json").read_text())
    if frozen["files"] != candidate_inventory(output):
        raise ValueError("candidate artifacts changed after the pre-confirmation freeze")
    return frozen


def child(config_path, name, label, extra=()):
    output, config = config_path.parent, json.loads(config_path.read_text())
    command = [sys.executable, "-B", str(HERE / name), "--config", str(config_path), *extra]
    environment = dict(os.environ, PYTHONPATH=config["source_root"] + os.pathsep + str(HERE),
                       OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    started = time.perf_counter()
    with (output / (label + ".stdout")).open("x") as stdout, (output / (label + ".stderr")).open("x") as stderr:
        result = subprocess.run(command, env=environment, stdout=stdout, stderr=stderr, timeout=180)
    record = {"command": command, "returncode": result.returncode, "wall_seconds": time.perf_counter() - started}
    from producer import write_json
    write_json(output / (label + "_PROCESS.json"), record)
    if result.returncode:
        raise RuntimeError("child failed; exact logs retained: " + label)
    return record


def run(args):
    sys.path.insert(0, str(args.source_root))
    from producer import FAMILY, SEED, PolicyCellOwner, components, learner, produce, protocol, retain, require, write_json
    from decisions import adopt
    from checks import admission_refusals
    from joint_owner import SOURCE
    from task import episodes

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    settings, started = protocol(), time.perf_counter()
    if args.development:
        require(args.source_freeze is None, "development does not consume a formal freeze")
        frozen = {"schema": "hepta.native-policy-integration-source-freeze.v1", "boundary": "development-only", "files": source_inventory()}
    else:
        require(args.source_freeze is not None, "formal execution requires the reviewed pre-result source freeze")
        frozen = json.loads(args.source_freeze.read_text())
        require(frozen["boundary"] != "development-only", "development source cannot authorize fresh confirmation")
    verify_source(frozen)
    write_json(output / "SOURCE_FREEZE.json", frozen)
    config = {"schema": "hepta.native-policy-integration.v1", "output": str(output),
        "artifact_root": str(args.artifact_root), "score_root": str(args.score_root), "source_root": str(args.source_root),
        "source_freeze": frozen, "development_only": args.development}
    write_json(output / "TRAIN_CONFIG.json", config)
    report = {"schema": "hepta.native-policy-integration-result.v1", "status": "STARTED",
        "development_only": args.development, "source_freeze": frozen, "upstream": SOURCE,
        "learner": learner(), "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "scope": {"native_owner": False, "host_probability": True, "total_compute_metered": False,
                  "better_learning_rule_than_incumbent": False, "global_credit": False, "RSI": False}}
    write_json(output / "START.json", report)
    try:
        retain(config, output)
        admission_refusals(config, output)
        candidates = produce(config, output)
        write_json(output / "CANDIDATES_FROZEN.json", {"schema": "hepta.native-policy-candidate-freeze.v1",
            "source_freeze_sha256": checksum(output / "SOURCE_FREEZE.json"), "files": candidate_inventory(output),
            "candidate_identities": {name: cell.identity.digest for name, cell in candidates.items()},
            "confirmation_generated": False, "development_only": args.development})
        confirmation_run = child(output / "TRAIN_CONFIG.json", "confirm_native.py", "CONFIRMATION")
        config.update(adopt(config, candidates))
        phase = settings["development_serving_phase"] if args.development else settings["serving_phase"]
        data = episodes(SEED, FAMILY, phase, settings["serving_rows"], settings["length"])
        with (output / "SERVING.npz").open("xb") as stream:
            np.savez_compressed(stream, **data)
        config.update(phase=phase, serving_sha256=checksum(output / "SERVING.npz"))
        write_json(output / "CONFIG.json", config)
        runs, receipts = [], []
        for label, start, stop, prefix in (("FIRST", 0, 8, False), ("SECOND", 8, 16, True), ("REPLAY", 0, 16, False)):
            path = output / ("SERVE_" + label + ".json")
            extra = ["--start", str(start), "--stop", str(stop), "--receipt", str(path)]
            runs.append(child(output / "CONFIG.json", "serve_policy.py", "SERVE_" + label,
                              extra + (["--replay-prefix"] if prefix else [])))
            receipts.append(json.loads(path.read_text()))
        first, second, replay = receipts
        original = first["episodes"] + second["episodes"]
        require(original == replay["episodes"] and second["replayed_prefix"] == original[0], "exact serving replay differs")
        require(not (replay["new_intents"] or replay["score_native_calls"] or replay["trace_native_calls"]), "replay issued new work")
        require(second["state"] == replay["state"] and second["state"]["cursor"] == 18 and
                all(item["accepted_snapshot"] == config["accepted_snapshot"] for item in receipts), "restart changed native state or cohort")
        with sqlite3.connect(output / "owner.sqlite") as db:
            require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "owner database integrity differs")
            tables = ("cells", "intents", "history", "population_consumed", "joint_consumers", "joint_transitions",
                      "policy_versions_v1", "policy_migrations_v1", "hia_cell_receipts_v1", "hia_cell_resets_v1")
            counts = {table: db.execute("SELECT count(*) FROM " + table).fetchone()[0] for table in tables}
            require(counts["population_consumed"] == 2304 and counts["policy_versions_v1"] == 2 and
                    counts["policy_migrations_v1"] == counts["joint_transitions"] == 1 and counts["hia_cell_resets_v1"] == 2 and
                    not db.execute("SELECT count(*) FROM intents WHERE status!='committed'").fetchone()[0], "durable transition counts differ")
        verify_candidates(output)
        verify_source(frozen)
        feedback = {kind: 2 + sum(item[kind + "_native_calls"] for item in receipts) for kind in ("score", "trace")}
        require(feedback == {"score": 18, "trace": 18}, "feedback native calls differ")
        report.update(status="PASS_NATIVE_TRAIN_POLICY_MODEL_RESTART_REPLAY", counts=counts,
            confirmation_process=confirmation_run, serving_processes=runs, serving_phase=phase,
            serving_correct=sum(item["correct"] for item in original), serving_rows=len(original),
            candidate_identities={name: cell.identity.digest for name, cell in candidates.items()},
            training_native_calls=7168, training_parameter_updates=1024, feedback_native_calls=feedback,
            accepted_policy=config["accepted_policy"], native_feedback_cursor=18, exact_replay=True,
            candidate_freeze_sha256=checksum(output / "CANDIDATES_FROZEN.json"),
            confirmation_sha256=checksum(output / "CONFIRMATION.json"), decisions_sha256=checksum(output / "DECISIONS.json"),
            admission_refusals_sha256=checksum(output / "ADMISSION_REFUSALS.json"))
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        write_json(output / "REPORT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "development_only", "training_native_calls", "feedback_native_calls", "serving_correct", "wall_seconds")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-root", "artifact-root", "score-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-freeze", type=Path)
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    for name in ("source_root", "artifact_root", "score_root", "output"):
        setattr(args, name, getattr(args, name).resolve())
    run(args)
