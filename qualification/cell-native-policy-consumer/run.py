"""Qualify a frozen native candidate through original policy and consumer owners."""

import argparse
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import time

from bootstrap import load, verify


def worker(args, source):
    import numpy as np
    from cutover import native_score
    from hia_state import NativeKernel, read_state
    from owner_data import GROUP, sha, write_json
    from policy_owner import PolicyCellOwner
    from serve import episode, validate_native_contract
    config = json.loads(args.worker.read_text())
    if source != config["source"]:
        raise ValueError("worker imported a different exact source snapshot")
    output = Path(config["output"])
    if sha(output / "SERVING.npz") != config["serving_sha256"]:
        raise ValueError("serving data changed")
    with np.load(output / "SERVING.npz", allow_pickle=False) as saved:
        data = {key: saved[key].copy() for key in saved.files}
    trace = NativeKernel(args.research_root, output / "native-cache")
    score = native_score(config["score_root"])
    validate_native_contract(config, trace, score)
    owner = PolicyCellOwner(output / "owner.sqlite")
    try:
        if owner.policy_snapshot() != config["accepted_policy_snapshot"]:
            raise ValueError("consumer no longer has the accepted policy and models")
        before = owner.db.execute("SELECT count(*) FROM intents").fetchone()[0]
        prefix = episode(owner, config, data, 0, trace, score) if args.replay_prefix else None
        if prefix is not None and (trace.native_calls or score.native_calls):
            raise ValueError("prefix replay repeated native execution")
        episodes = [episode(owner, config, data, index, trace, score) for index in range(args.start, args.stop)]
        record = {"pid": os.getpid(), "episodes": episodes, "prefix": prefix,
                  "new_intents": owner.db.execute("SELECT count(*) FROM intents").fetchone()[0] - before,
                  "score_native_calls": score.native_calls, "trace_native_calls": trace.native_calls,
                  "state": read_state(owner.db, config["native_binding"]), "snapshot": owner.snapshot(GROUP)}
        verify(source)
        write_json(args.receipt, record)
        if args.exit_after_commit:
            with args.receipt.open("rb") as diagnostic:
                os.fsync(diagnostic.fileno())
            os._exit(config["protocol"]["process_exit_after_first_committed_episode"])
        print(json.dumps({"acknowledged": True, "new_intents": record["new_intents"]}))
    finally:
        owner.close()


def qualify(args, source):
    import numpy as np
    from frozen_candidate import known_panel, reproduce_native, restore_inputs
    from owner_data import (FAMILY, SEED, JointCellOwner, applied, components, part,
                            retain_observations, sha, write_json)
    from models import load_models
    from policy_path import integrate
    from task import episodes
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((Path(__file__).parent / "PROTOCOL.json").read_text())
    started, cpu = time.perf_counter(), time.process_time()
    report = {"status": "STARTED", "protocol": protocol, "source": source,
              "python": platform.python_version(), "numpy": np.__version__, "host": platform.machine()}
    write_json(output / "SOURCE_START.json", source)
    for name in source["files"]:
        kind, relative = name.split("/", 1)
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((Path(source["roots"][kind]) / relative).read_bytes())
    try:
        roots = restore_inputs(output)
        retain_observations(roots["artifacts"], output)
        candidate, reproduction = reproduce_native(output, roots, protocol)
        parents = components(roots["artifacts"], output)
        owner = JointCellOwner(output / "owner.sqlite")
        try:
            pred_receipt = applied(owner.step(part("learn"), parents["learn"], "native-policy:produce-pred", {"cell": "pred"}))
            write_json(output / "PRED_PRODUCER_RECEIPT.json", pred_receipt)
        finally:
            owner.close()
        pred = load_models(output / "producer-pred", "train:0")["pred_candidate"]
        panel = known_panel(output, roots, candidate)
        accepted = integrate(output, roots, candidate, pred, reproduction, panel, protocol)
        serving_phase = protocol["development_serving_phase" if args.development else "serving_phase"]
        data = episodes(SEED, FAMILY, serving_phase, protocol["serving_rows"], protocol["length"])
        with (output / "SERVING.npz").open("xb") as stream:
            np.savez_compressed(stream, **data)
        config = {**accepted, "output": str(output), "artifact_root": str(roots["artifacts"]),
                  "score_root": str(roots["score"]), "serving_sha256": sha(output / "SERVING.npz"),
                  "protocol": protocol, "source": source, "serving_phase": serving_phase}
        write_json(output / "CONFIG.json", config)
        runs, results = [], []
        for name, start, stop, prefix, expected_exit in (
            ("postcommit_exit", 0, 1, False, protocol["process_exit_after_first_committed_episode"]),
            ("recovery", 0, 8, False, 0), ("continuation", 8, 16, True, 0), ("replay", 0, 16, False, 0)):
            receipt = output / (name + ".json")
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "--research-root", str(args.research_root),
                       "--upstream-source", str(args.upstream_source), "--worker", str(output / "CONFIG.json"),
                       "--start", str(start), "--stop", str(stop), "--receipt", str(receipt)]
            command += ["--development"] if args.development else ["--source-commit", args.source_commit]
            if prefix:
                command.append("--replay-prefix")
            if expected_exit:
                command.append("--exit-after-commit")
            wall = time.perf_counter()
            process = subprocess.run(command, capture_output=True, env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"))
            (output / (name + ".stdout")).write_bytes(process.stdout)
            (output / (name + ".stderr")).write_bytes(process.stderr)
            runs.append({"name": name, "returncode": process.returncode, "expected_returncode": expected_exit,
                         "wall_seconds": time.perf_counter() - wall, "receipt": receipt.name})
            if process.returncode != expected_exit:
                raise ValueError("worker failed: " + name + "; inspect its retained stderr")
            results.append(json.loads(receipt.read_text()))
        interrupted, recovered, continued, replay = results
        originals = recovered["episodes"] + continued["episodes"]
        if (interrupted["episodes"][0] != originals[0] or continued["prefix"] != originals[0]
            or replay["episodes"] != originals or replay["new_intents"]
            or [r["score_native_calls"] for r in results] != [1, 7, 8, 0]
            or [r["trace_native_calls"] for r in results] != [1, 7, 8, 0]
            or replay["state"]["cursor"] != 17):
            raise ValueError("interrupted consumption, exact replay or native execution count differs")
        with sqlite3.connect(output / "owner.sqlite") as db:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("original owner database integrity failed")
            counts = {name: db.execute("SELECT count(*) FROM " + name).fetchone()[0] for name in
                      ("intents", "population_consumed", "joint_consumers", "joint_transitions", "policy_versions_v1",
                       "policy_migrations_v1", "hia_cell_receipts_v1", "hia_cell_resets_v1")}
            if counts["population_consumed"] != 2304 or db.execute("SELECT count(*) FROM intents WHERE status!='committed'").fetchone()[0]:
                raise ValueError("source observations or original intents are not settled")
        verify(source)
        report.update(status="PASS_NATIVE_RULE_MODEL_AND_ORIGINAL_CONSUMER", candidate_identity=candidate.identity.digest,
                      native_training_calls=reproduction["native_calls"], native_training_trace_reproduced=True,
                      serving_rows=len(originals), serving_phase=serving_phase, serving_correct=sum(row["correct"] for row in originals),
                      counts=counts, processes=runs, exact_replay=True, postcommit_process_exit_recovered=True,
                      max_host_reference_probability_error=max(row["probability_max_difference"] for row in originals),
                      native_feedback_calls={"score": 17, "trace": 17}, policy_migrations=1, explicit_trace_resets=2,
                      scope="original trusted Python policy/transaction/inference owners with actual retained HIA arithmetic; no production or RSI")
    except BaseException as error:
        report.update(status="FAILED", error=repr(error), processes=locals().get("runs", []))
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - started, parent_cpu_seconds=time.process_time() - cpu)
        write_json(output / "REPORT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "serving_rows", "serving_correct", "wall_seconds")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research-root", required=True, type=Path)
    parser.add_argument("--upstream-source", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source-commit")
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=0)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--replay-prefix", action="store_true")
    parser.add_argument("--exit-after-commit", action="store_true")
    args = parser.parse_args()
    args.research_root, args.upstream_source = args.research_root.resolve(), args.upstream_source.resolve()
    source = load(args.research_root, args.upstream_source, source_commit=args.source_commit, development=args.development)
    (worker if args.worker else qualify)(args, source)


if __name__ == "__main__":
    main()
