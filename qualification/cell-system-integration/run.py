"""Execute the fixed candidate through original training, cutover and serving."""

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


def inputs(committed, commit=None):
    paths = [HERE / name for name in ("owner_data.py", "cutover.py", "serve.py", "run.py", "README.md")]
    paths += [HERE.parent / package / name for package, names in (
        ("cell-complementarity", ["models.py", "task.py", "PROTOCOL_MANIFEST.json"]),
        ("cell-joint-adoption", ["joint_owner.py", "joint_consumer.py", "source_pin.py"]),
        ("cell-hia-state-integration", ["hia_state.py"]),
        ("cell-hia-local-credit", ["native_score.py"])) for name in names]
    commit = commit or subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    records = {}
    for path in paths:
        relative = str(path.relative_to(REPO))
        raw = path.read_bytes()
        if committed:
            original = subprocess.check_output(["git", "-C", str(REPO), "show", commit + ":" + relative])
            if raw != original:
                raise ValueError("qualification source differs from committed input: " + relative)
        records[relative] = hashlib.sha256(raw).hexdigest()
    return {"commit": commit, "committed_inputs_required": committed, "files": records}


def child(config_path, source_root, start, stop, label, replay_prefix=False):
    output = config_path.parent
    command = [sys.executable, "-B", str(HERE / "serve.py"), "--config", str(config_path),
               "--start", str(start), "--stop", str(stop), "--receipt", str(output / (label + ".json"))]
    if replay_prefix:
        command.append("--replay-prefix")
    environment = dict(os.environ, PYTHONPATH=str(source_root) + os.pathsep + str(HERE),
                       OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    started = time.perf_counter()
    with (output / (label + ".stdout")).open("x") as stdout, (output / (label + ".stderr")).open("x") as stderr:
        result = subprocess.run(command, env=environment, stdout=stdout, stderr=stderr, timeout=120)
    if result.returncode:
        raise RuntimeError("fresh serving process failed; retained logs: " + label)
    receipt = json.loads((output / (label + ".json")).read_text())
    return receipt, {"command": command, "returncode": result.returncode,
                     "wall_seconds": time.perf_counter() - started, "receipt_sha256": checksum(output / (label + ".json"))}


def run(args):
    sys.path.insert(0, str(args.source_root))
    from owner_data import (FAMILY, SEED, components, committed_data, produce_candidates,
                            retain_observations, write_json)
    from cutover import adopt
    from task import episodes
    from joint_owner import SOURCE

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    source = inputs(not args.development)
    artifact_root = args.confirmation_root / (FAMILY + "-" + str(SEED))
    report = {"schema": "hepta.cell.original-owner-integration.v1", "status": "STARTED",
              "development_only": args.development, "source": source, "upstream": SOURCE,
              "native_score_report_sha256": checksum(args.score_root / "REPORT.json"),
              "scope": {"existing_python_owner": True, "full_hia_owner": False, "native_agentd": False,
                        "external_business_effects": False, "RSI": False, "new_scientific_confirmation": False}}
    write_json(output / "START.json", report)
    try:
        retain_observations(artifact_root, output)
        parents = components(artifact_root, output)
        selected, provenance = committed_data(output, parents)
        write_json(output / "COMMITTED_SOURCE.json", provenance)
        negative = output / "negative_missing_observation"
        negative.mkdir()
        (negative / "TEACHER.json").write_bytes((output / "TEACHER.json").read_bytes())
        with sqlite3.connect(output / "owner.sqlite") as original, sqlite3.connect(negative / "owner.sqlite") as copied:
            original.backup(copied)
            copied.execute("DELETE FROM intents WHERE rowid=(SELECT rowid FROM intents WHERE request='train:000' LIMIT 1)")
            copied.commit()
        try:
            committed_data(negative, parents)
        except (ValueError, KeyError) as error:
            write_json(negative / "REFUSAL.json", {"refused": True, "error": str(error)})
        else:
            raise ValueError("missing committed observation was silently accepted")
        candidates = produce_candidates(artifact_root, output)
        accepted, native_binding, credit_contract = adopt(args.confirmation_root, output, args.score_root, candidates)
        phase = 93 if args.development else 3
        serving = episodes(SEED, FAMILY, phase, 16, 8)
        with (output / "SERVING.npz").open("xb") as stream:
            np.savez_compressed(stream, **serving)
        config = {"schema": "hepta.cell.integration-serving.v1", "output": str(output),
                  "artifact_root": str(artifact_root), "score_root": str(args.score_root),
                  "accepted_snapshot": accepted, "native_binding": native_binding,
                  "native_credit_contract": credit_contract,
                  "phase": phase, "serving_sha256": checksum(output / "SERVING.npz"), "source": source}
        write_json(output / "CONFIG.json", config)
        first, first_run = child(output / "CONFIG.json", args.source_root, 0, 8, "SERVE_FIRST")
        second, second_run = child(output / "CONFIG.json", args.source_root, 8, 16, "SERVE_SECOND", True)
        replay, replay_run = child(output / "CONFIG.json", args.source_root, 0, 16, "SERVE_REPLAY")
        originals = first["episodes"] + second["episodes"]
        if originals != replay["episodes"] or second["replayed_prefix"] != originals[0]:
            raise ValueError("fresh process replay changed the accepted inference receipts")
        if replay["new_intents"] or replay["score_native_calls"] or replay["trace_native_calls"]:
            raise ValueError("replayed committed consumers issued new work")
        if any(item["accepted_snapshot"] != accepted for item in (first, second, replay)):
            raise ValueError("serving accepted another cohort")
        if second["state"] != replay["state"] or second["state"]["cursor"] != 17:
            raise ValueError("durable native feedback state did not survive process restart")
        with sqlite3.connect(output / "owner.sqlite") as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("owner database integrity differs")
            counts = {name: db.execute("SELECT count(*) FROM " + name).fetchone()[0]
                      for name in ("cells", "intents", "history", "population_consumed", "joint_consumers", "joint_transitions", "hia_cell_receipts_v1", "hia_cell_resets_v1")}
            if counts["population_consumed"] != 2304 or db.execute("SELECT count(*) FROM intents WHERE status!='committed'").fetchone()[0]:
                raise ValueError("training consumption or original intent settlement differs")
        if inputs(not args.development, source["commit"]) != source:
            raise ValueError("source changed during integration qualification")
        report.update(status="PASS_ORIGINAL_OWNER_TRAIN_ADOPT_RESTART_NATIVE_FEEDBACK",
            training_observations={"perception": 256, "memory": 256, "temporal": 2048},
            reproduced_candidate_identities={name: value.identity.digest for name, value in candidates.items()},
            accepted_snapshot=accepted, serving_phase=phase, serving_rows=len(originals),
            correct=sum(item["correct"] for item in originals), exact_replay=True, counts=counts,
            process_runs=[first_run, second_run, replay_run], native_feedback_cursor=17,
            score_native_calls=1 + first["score_native_calls"] + second["score_native_calls"] + replay["score_native_calls"],
            trace_native_calls=1 + first["trace_native_calls"] + second["trace_native_calls"] + replay["trace_native_calls"],
            wall_seconds=time.perf_counter() - started, parent_cpu_seconds=time.process_time() - cpu,
            claims={"actual_committed_data_reconstruction": True, "actual_original_candidate_producers": True,
                    "atomic_mem_pred_and_trace_reset": True, "seven_responsibilities_invoked": True,
                    "fresh_process_accepted_model_consumption": True, "native_supervised_feedback": True,
                    "hia_native_parameter_training": False, "global_credit": False, "architecture_advantage": False, "RSI": False})
    except BaseException as error:
        report.update(status="FAILED", error=repr(error), wall_seconds=time.perf_counter() - started)
        raise
    finally:
        write_json(output / "REPORT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "serving_rows", "correct", "score_native_calls", "trace_native_calls", "wall_seconds")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--confirmation-root", required=True, type=Path)
    parser.add_argument("--score-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    for name in ("source_root", "confirmation_root", "score_root"):
        setattr(args, name, getattr(args, name).resolve())
    run(args)


if __name__ == "__main__":
    main()
