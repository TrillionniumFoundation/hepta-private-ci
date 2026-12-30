"""Finite explicit host-to-native execution migration; trusted research only."""

import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from pins import HERE, load, restore, sha, verify, write


def database_digest(owner):
    return hashlib.sha256("\n".join(owner.db.iterdump()).encode()).hexdigest()


def worker(args, source_record):
    import numpy as np
    from consumer import episode
    from execution_owner import ExecutionCellOwner
    from native_provider import NativeForward, require
    from models import load_models
    from owner_data import GROUP, part
    from hia_state import read_state
    config = json.loads(args.worker.read_text())
    require(config["source"] == source_record, "worker source differs from accepted execution")
    output = Path(config["output"])
    require(sha(output / "SERVING.npz") == config["serving_sha256"], "new serving data changed")
    with np.load(output / "SERVING.npz", allow_pickle=False) as saved:
        data = {key: saved[key].copy() for key in saved.files}
    kernel = NativeForward(config["library"], config["core"])
    owner = ExecutionCellOwner(output / "owner.sqlite")
    try:
        require(owner.execution_snapshot() == config["accepted_execution_snapshot"], "worker restored a different execution version")
        original = load_models(Path(config["predecessor"]) / "producer-mem", "train:0")["mem_candidate"]
        probe = owner.consume(GROUP, "execution:host-probe", config["old_config"]["accepted_snapshot"],
            [(part("mem"), original, "execution:host-probe-step", {"inputs": [config["probe_cue"]]})])
        require(probe == config["host_probe"], "old host receipt identity changed after native migration")
        before = owner.db.execute("SELECT count(*) FROM intents").fetchone()[0]
        prefix = episode(owner, config, data, 0, kernel) if args.replay_prefix else None
        require(prefix is None or kernel.calls == 0, "committed prefix repeated native inference")
        rows = [episode(owner, config, data, index, kernel) for index in range(args.start, args.stop)]
        result = {"pid": os.getpid(), "episodes": rows, "prefix": prefix, "native_forward_calls": kernel.calls,
            "new_intents": owner.db.execute("SELECT count(*) FROM intents").fetchone()[0] - before,
            "state": read_state(owner.db, config["native_binding"]), "old_host_receipt_preserved": True,
            "reference_native_calls": 0, "host_reference_work_is_recomputed": True}
        require(owner.execution_snapshot() == config["accepted_execution_snapshot"], "worker changed admitted execution")
        verify(source_record)
        write(args.receipt, result)
        if args.exit_after_commit:
            with args.receipt.open("rb") as diagnostic:
                os.fsync(diagnostic.fileno())
            os._exit(config["protocol"]["postcommit_exit_code"])
        print(json.dumps({"acknowledged": True, "native_forward_calls": kernel.calls}))
    finally:
        owner.close()


def qualify(args, source_record):
    import numpy as np
    from cutover import binding, native_score
    from evaluation import candidate_check
    from execution_owner import ExecutionCellOwner, next_group, proposal
    from hia_state import NativeKernel, read_state
    from joint_owner import proposal as model_proposal
    from models import load_models
    from native_provider import NativeForward, contract, make_target, require
    from owner_data import FAMILY, GROUP, SEED, part
    from policy_owner import PolicyCellOwner
    from serve import episode as old_episode
    from task import episodes
    from hepta_cells.component_types import Qualification, digest
    from hepta_cells.semantic import LocalHead
    from hepta_cells.semantic_component import SemanticComponent
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    started, cpu = time.perf_counter(), time.process_time()
    report = {"status": "STARTED", "source": source_record, "protocol": protocol, "development": args.development}
    write(output / "SOURCE.json", source_record)
    for name in source_record["files"]:
        destination = output / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((Path(source_record["root"]) / name).read_bytes())
    runs = []
    try:
        old_config = restore(args.predecessor_root, output)
        predecessor = output / "predecessor"
        (output / "native").mkdir()
        for name, source in (("linear.so", args.forward_library), ("linear.core.json", args.forward_core)):
            shutil.copyfile(source, output / "native" / name)
        kernel = NativeForward(output / "native/linear.so", output / "native/linear.core.json")
        trace = NativeKernel(args.research_root, output / "trace-cache")
        score = native_score(old_config["score_root"])
        host = load_models(predecessor / "producer-mem", "train:0")["mem_candidate"]
        pred = load_models(predecessor / "producer-pred", "train:0")["pred_candidate"]
        target = make_target(host, kernel)
        with np.load(predecessor / "SERVING.npz", allow_pickle=False) as saved:
            retained = {key: saved[key].copy() for key in saved.files}
        refusals = []

        def refused(owner, name, call, fragment):
            before = database_digest(owner)
            native_before = kernel.calls
            try:
                call()
            except ValueError as error:
                require(fragment in str(error) and before == database_digest(owner) and kernel.calls == native_before,
                        "refusal reason, unchanged database or zero-native count differs: " + name)
                refusals.append({"case": name, "reason": str(error), "unchanged_database": True, "native_calls": 0})
            else:
                raise ValueError("required refusal did not occur: " + name)

        legacy = PolicyCellOwner(output / "owner.sqlite")
        try:
            require(legacy.policy_snapshot() == old_config["accepted_policy_snapshot"], "predecessor policy differs")
            old_group = legacy.snapshot(GROUP)
            # An immediate-successor negative fixture reaches the original
            # frozen-component guard instead of failing first on provenance.
            lineage = host.bundle.training_lineage
            illegal_bundle = host.bundle.successor("artifact:mem:illegal-local-execution", target.bundle.components,
                lineage["dataset"], lineage["update_rule"], lineage["evaluation_profile"])
            illegal_local_update = SemanticComponent(target._pool, target._cell, illegal_bundle)
            ordinary = model_proposal(old_group, {"mem": illegal_local_update})
            evaluation_digest = digest("original-local-update-must-not-authorize-backend-cutover")
            decision = Qualification(ordinary["source_digest"], ordinary["candidate_digest"], evaluation_digest)
            legacy.qualify = lambda request: asdict(request) == asdict(decision)
            refused(legacy, "ordinary head adoption cannot change backend", lambda: legacy.adopt_joint(
                GROUP, "execution:illegal-local-update", old_group, {"mem": illegal_local_update}, evaluation_digest), "update changed frozen components")
            refused(legacy, "wrong native Core identity", lambda: NativeForward(output / "native/linear.so", output / "native/linear.so"), "identity differs")
        finally:
            legacy.close()

        envelope = {"source_identity": host.identity.digest, "target_identity": target.identity.digest,
            "native_contract_digest": digest(contract(kernel)), "evaluator_digest": digest("trusted-host-execution-compatibility-v1"),
            "protocol_digest": digest(protocol), "population_plan_digest": old_config["accepted_snapshot"]["population_plan_digest"], "max_migrations": 1}
        owner = ExecutionCellOwner(output / "owner.sqlite", execution_envelope=envelope, initial_source=host)
        try:
            probe_cue = retained["cue"][0].tolist()
            host_probe = owner.consume(GROUP, "execution:host-probe", old_group,
                [(part("mem"), host, "execution:host-probe-step", {"inputs": [probe_cue]})])
            source = owner.execution_snapshot()
            old_state = read_state(owner.db, old_config["native_binding"])
            new_binding = binding(next_group(old_group, target), trace)
            state_plan = {"old_binding": old_config["native_binding"], "new_binding": new_binding,
                          "old_state_digest": old_state["state_digest"], "cursor": old_state["cursor"], "decision": "explicit zero reset"}
            checks = candidate_check(host, target, pred, retained, protocol["development_rows" if args.development else "serving_rows"])
            write(output / "CANDIDATE_CHECK.json", checks)
            evaluation = {"candidate_check_sha256": sha(output / "CANDIDATE_CHECK.json"),
                          "old_serving_sha256": sha(predecessor / "SERVING.npz"), "scope": checks["scope"]}
            bound = proposal(source, host, target, state_plan)
            qualified = {"source_digest": bound["source_digest"], "migration_digest": bound["migration_digest"],
                         "evaluation_digest": digest(evaluation), "evaluator_digest": envelope["evaluator_digest"]}
            call = ("execution:host-to-native", source, host, target, state_plan, digest(evaluation), trace)
            refused(owner, "missing separate execution decision", lambda: owner.migrate_execution(*call), "host did not qualify")
            changed_weights = host._cell.head.first.copy()
            changed_weights[0, 0] -= 1 / (1 << 24)
            changed_weights[0, 1] += 1 / (1 << 24)
            bad_parameters = make_target(host, kernel, head=LocalHead(changed_weights, host._cell.head.bias))
            refused(owner, "changed learned parameters", lambda: owner.migrate_execution(
                "execution:bad-parameters", source, host, bad_parameters, state_plan, digest(evaluation), trace), "changed frozen parameters")
            bad_numeric = make_target(host, kernel, numeric=digest("unsupported-numeric-contract"))
            refused(owner, "wrong numeric profile", lambda: owner.migrate_execution(
                "execution:bad-numeric", source, host, bad_numeric, state_plan, digest(evaluation), trace), "numeric/composition contract")
            pred_before = [tuple(row) for row in owner.db.execute("SELECT c.* FROM cells c JOIN population_partitions p ON p.partition=c.partition WHERE p.cell_id='pred' ORDER BY c.partition")]
            observations_before = owner.db.execute("SELECT count(*) FROM population_consumed").fetchone()[0]
            owner.execution_qualify = lambda request: request == qualified
            receipt = owner.migrate_execution(*call)
            require(owner.migrate_execution(*call) == receipt, "execution acknowledgment replay changed")
            reset = read_state(owner.db, new_binding)
            require(not any(reset["eligibility"]) and reset["cursor"] == old_state["cursor"]
                    and receipt["source_owner_state"]["steps"] > 0 and receipt["target_owner_state"]["steps"] == 0,
                    "MEM owner state or native trace reset failed")
            pred_after = [tuple(row) for row in owner.db.execute("SELECT c.* FROM cells c JOIN population_partitions p ON p.partition=c.partition WHERE p.cell_id='pred' ORDER BY c.partition")]
            require(pred_before == pred_after and observations_before == owner.db.execute("SELECT count(*) FROM population_consumed").fetchone()[0], "backend migration changed PRED state or consumed training observations")
            refused(owner, "stale source snapshot for new consumption", lambda: owner.consume(
                GROUP, "execution:stale-consumer", old_group, [(part("mem"), host, "execution:stale", {"inputs": [probe_cue]})]), "snapshot is no longer")
            refused(owner, "stale execution predecessor", lambda: owner.migrate_execution(
                "execution:stale-migration", *call[1:]), "predecessor snapshot is stale")
            before_replay, native_before = database_digest(owner), kernel.calls
            replay = [old_episode(owner, old_config, retained, index, trace, score) for index in range(len(retained["cue"]))]
            expected_replay = json.loads((predecessor / "replay.json").read_text())["episodes"]
            require(replay == expected_replay and database_digest(owner) == before_replay
                    and kernel.calls == native_before and score.native_calls == trace.native_calls == 0,
                    "old physical outcomes, receipt identities or replay work changed")
            accepted = owner.execution_snapshot()
            write(output / "MIGRATION.json", {"envelope": envelope, "receipt": receipt, "refusals": refusals,
                "evaluation": evaluation, "reset_state": reset, "source_execution_snapshot": source,
                "accepted_execution_snapshot": accepted, "PRED_state_unchanged": True,
                "old_serving_receipts_preserved": len(replay), "old_replay_native_calls": 0,
                "old_replay_host_reference_work_recomputed": True})
        finally:
            owner.close()
        finish(args, source_record, output, protocol, kernel, target, old_config, host_probe, probe_cue,
               predecessor, accepted, receipt, new_binding, reset, report, runs)
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report.update(processes=runs, wall_seconds=time.perf_counter() - started, parent_cpu_seconds=time.process_time() - cpu)
        write(output / "REPORT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "serving_phase", "serving_rows", "successor_native_calls", "wall_seconds")}))


def finish(args, source_record, output, protocol, kernel, target, old_config, host_probe, probe_cue,
           predecessor, accepted, receipt, new_binding, reset, report, runs):
    import numpy as np
    from execution_owner import ExecutionCellOwner
    from hia_state import read_state
    from native_provider import contract, require
    from owner_data import FAMILY, SEED
    from task import episodes
    rows = protocol["development_rows" if args.development else "serving_rows"]
    phase = protocol["development_phase" if args.development else "serving_phase"]
    data = episodes(SEED, FAMILY, phase, rows, protocol["length"])
    with (output / "SERVING.npz").open("xb") as stream:
        np.savez_compressed(stream, **data)
    config = {"output": str(output), "predecessor": str(predecessor), "old_config": old_config,
        "library": str(output / "native/linear.so"), "core": str(output / "native/linear.core.json"),
        "source": source_record, "protocol": protocol, "target_bundle": target.bundle.record(),
        "accepted_execution_snapshot": accepted, "accepted_snapshot": receipt["accepted_group"],
        "native_binding": new_binding, "serving_sha256": sha(output / "SERVING.npz"),
        "probe_cue": probe_cue, "host_probe": host_probe, "serving_phase": phase}
    write(output / "CONFIG.json", config)
    results = []
    for name, start, stop, prefix, expected_exit in (("postcommit_exit", 0, 1, False, protocol["postcommit_exit_code"]),
            ("recovery", 0, rows // 2, False, 0), ("continuation", rows // 2, rows, True, 0), ("replay", 0, rows, False, 0)):
        path = output / (name + ".json")
        command = [sys.executable, "-B", str(HERE / "run.py"), "--research-root", str(args.research_root),
            "--upstream-source", str(args.upstream_source), "--worker", str(output / "CONFIG.json"),
            "--start", str(start), "--stop", str(stop), "--receipt", str(path)]
        command += ["--development"] if args.development else ["--source-commit", args.source_commit]
        if prefix:
            command.append("--replay-prefix")
        if expected_exit:
            command.append("--exit-after-commit")
        stage = time.perf_counter()
        process = subprocess.run(command, capture_output=True, env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"))
        (output / (name + ".stdout")).write_bytes(process.stdout)
        (output / (name + ".stderr")).write_bytes(process.stderr)
        runs.append({"name": name, "returncode": process.returncode, "expected_returncode": expected_exit, "wall_seconds": time.perf_counter() - stage})
        require(process.returncode == expected_exit, "worker failed; inspect retained stderr: " + name)
        results.append(json.loads(path.read_text()))
    interrupted, recovered, continued, replay = results
    original = recovered["episodes"] + continued["episodes"]
    require(interrupted["episodes"][0] == original[0] == continued["prefix"] and replay["episodes"] == original
        and replay["new_intents"] == 0 and [result["native_forward_calls"] for result in results] == [1, rows // 2 - 1, rows - rows // 2, 0],
        "native serving, postcommit recovery or zero-native replay failed")
    owner = ExecutionCellOwner(output / "owner.sqlite")
    try:
        require(owner.execution_snapshot() == accepted and owner.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                and not owner.db.execute("SELECT 1 FROM intents WHERE status!='committed' LIMIT 1").fetchone(), "final owner integrity differs")
        require(read_state(owner.db, new_binding) == reset, "inference-only serving changed eligibility state")
        counts = {name: owner.db.execute("SELECT count(*) FROM " + name).fetchone()[0] for name in (
            "intents", "joint_consumers", "joint_transitions", "population_consumed", "execution_versions_v1",
            "execution_migrations_v1", "hia_cell_receipts_v1", "hia_cell_resets_v1")}
    finally:
        owner.close()
    verify(source_record)
    report.update(status="PASS_EXPLICIT_NATIVE_EXECUTION_MIGRATION", serving_phase=phase, serving_rows=rows,
        serving_correct_descriptive=sum(item["correct_descriptive"] for item in original),
        candidate_evaluation_native_calls=kernel.calls, successor_native_calls=rows, replay_native_calls=0,
        feedback_native_calls=0, old_receipts_preserved=16, separate_execution_decision=True,
        counts=counts, target_identity=target.identity.digest, native_contract=contract(kernel),
        action_changes=sum(item["comparison"]["control"]["physical_action_changed"] for item in original),
        sufficient_action_margins=sum(item["comparison"]["control"]["margin_sufficient"] for item in original),
        scope="trusted Python research owner continuation with real native MEM forward; no main Rust production or RSI")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("research-root", "upstream-source"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("predecessor-root", "forward-library", "forward-core", "output", "worker", "receipt"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--source-commit")
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=0)
    parser.add_argument("--replay-prefix", action="store_true")
    parser.add_argument("--exit-after-commit", action="store_true")
    args = parser.parse_args()
    args.research_root, args.upstream_source = args.research_root.resolve(), args.upstream_source.resolve()
    record = load(args)
    (worker if args.worker else qualify)(args, record)


if __name__ == "__main__":
    main()
