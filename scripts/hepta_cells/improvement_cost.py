"""Counterbalanced timing of frozen programs; no new efficacy observations."""

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import time
import traceback

import numpy as np

from .improvement_program import Program
from .improvement_study import fit
from .lifecycle import CellOwner
from .retention import RetentionBank
from .retention_next_use import components, qualify_next_use
from .retention_study import source_hashes, write


def resident_cost(path, model, specification, inputs):
    """A resident owner serves fresh operations; no process restart is included."""
    setup_wall, calls = time.perf_counter_ns(), {"encoder_calls": 0}
    ports = components(model, specification, calls)
    owner = CellOwner(path / "owner.sqlite")
    setup_ns = time.perf_counter_ns() - setup_wall
    started, cpu, operations = time.perf_counter_ns(), time.process_time_ns(), 0
    try:
        for index in range(16):
            for task, (partition, component) in ports.items():
                # Deterministic unequal numeric inputs prevent identical-query caching.
                values = inputs[task][:2] + (index + 1) * 1e-8 * (
                    np.arange(inputs[task].shape[1]) + 1
                )
                result = owner.step(
                    partition,
                    component,
                    f"resident-{index}",
                    {"inputs": values.tolist()},
                )
                if result["status"] != "committed":
                    raise RuntimeError("resident fresh operation failed")
                operations += 1
    finally:
        owner.close()
    if calls["encoder_calls"] != operations:
        raise RuntimeError(
            "fresh resident operations did not invoke their feature backend"
        )
    return dict(
        operations=operations,
        feature_backend_calls=calls["encoder_calls"],
        open_owner_and_components_wall_ns=setup_ns,
        wall_ns=time.perf_counter_ns() - started,
        parent_cpu_ns=time.process_time_ns() - cpu,
        cold_subprocesses=0,
        input_scope="two archived numeric rows plus declared deterministic 1e-8 coordinate offsets; no labels",
    )


def run(evidence, output, *, rounds=2):
    """Reload original inputs and initial systems, never select a new program.

    Outer target arrays are not loaded. Fitted model digests must match their
    original sealed counterparts. All 24 arm orders are balanced across cases;
    the second round rotates the order. This repeats cost measurements, not
    independent tasks or scientific confirmations.
    """
    if type(rounds) is not int or not 1 <= rounds <= 4:
        raise ValueError("one to four bounded timing repetitions required")
    root, target = Path(evidence), Path(output)
    target.mkdir(exist_ok=False)
    manifest_raw = (root / "MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)

    def verified(path):
        raw = (root / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest[str(path)]:
            raise ValueError("original sealed source artifact changed")
        return raw

    original = json.loads(verified(Path("RESULT.json")))
    protocol = json.loads(verified(Path("PROTOCOL.json")))
    plan, digest = protocol["plan"], protocol["plan_sha256"]
    arms = ("parent", "generation1", "generation2", "ordinary_search")
    orders = list(itertools.permutations(arms))
    directories = sorted({row["directory"] for row in original["models"]})
    started, cpu, sources = (
        time.perf_counter_ns(),
        time.process_time_ns(),
        source_hashes(),
    )
    write(
        target,
        "PROTOCOL.json",
        dict(
            schema="hepta.frozen-program-timing.v2",
            original_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
            source_sha256=sources,
            rounds=rounds,
            orders=orders,
            independent_new_tasks=0,
            selection_allowed=False,
            native_thread_environment={
                k: os.environ.get(k)
                for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
            },
            cost_scope="same preloaded initial model and archived inner observations; fit, all proposals, checkpoint IO, original CellOwner calls, one specified cold replay and fresh inference; resident warm operations measured separately; parent and child CPU separated; no outer target arrays decoded for selection",
        ),
    )
    records = []
    try:
        for index, directory in enumerate(directories):
            initial_record = json.loads(verified(Path(directory) / "INITIAL.json"))
            initial, cursor = RetentionBank.restore(
                root / directory / "initial",
                manifest_sha256=initial_record["initial_checkpoint_sha256"],
                plan_sha256=digest,
            )
            if cursor != 2 or initial.digest != initial_record["initial_digest"]:
                raise ValueError("original initial system differs")
            inner_path, outer_path = (
                Path(directory) / "INNER_OBSERVATIONS.npz",
                Path(directory) / "OUTER_OBSERVATIONS.npz",
            )
            verified(inner_path)
            verified(outer_path)
            with np.load(root / inner_path, allow_pickle=False) as archive:
                data = {
                    role: {
                        task: {
                            field: archive[f"{role}-{task}-{field}"].copy()
                            for field in ("features", "targets")
                        }
                        for task in ("A0", "A1", "B")
                    }
                    for role in ("train", "development")
                }
            with np.load(root / outer_path, allow_pickle=False) as archive:
                inputs = {
                    task: archive[task + "-features"][:4].copy()
                    for task in ("A0", "A1", "B")
                }
            sealed = {
                r["fit"]["label"]: r
                for r in original["models"]
                if r["directory"] == directory
            }
            for repetition in range(rounds):
                case_root = target / f"case-{index}-round-{repetition}"
                case_root.mkdir()
                case = dict(path=case_root, initial=initial, data=data)
                for position, arm in enumerate(
                    orders[(index + 12 * repetition) % len(orders)]
                ):
                    before_wall, before_cpu, child_before = (
                        time.perf_counter_ns(),
                        time.process_time_ns(),
                        os.times(),
                    )
                    program = Program(**sealed[arm]["fit"]["program"])
                    model, receipt = fit(case, arm, program, plan, digest)
                    if model.digest != sealed[arm]["fit"]["selected_digest"]:
                        raise RuntimeError(
                            "timing reexecution changed the frozen fitted function"
                        )
                    specification = dict(
                        kind="factor",
                        checkpoint="model",
                        checkpoint_sha256=receipt["checkpoint_sha256"],
                        plan_sha256=digest,
                        model_digest=model.digest,
                        identity=hashlib.sha256(
                            f"{directory}:{repetition}:{arm}".encode()
                        ).hexdigest(),
                    )
                    next_use = qualify_next_use(
                        case_root / arm, model, specification, inputs
                    )
                    child_after = os.times()
                    cold_parent_cpu_ns, cold_wall_ns = (
                        time.process_time_ns() - before_cpu,
                        time.perf_counter_ns() - before_wall,
                    )
                    warm = resident_cost(case_root / arm, model, specification, inputs)
                    records.append(
                        dict(
                            case=directory,
                            seed=initial_record["seed"],
                            family=initial_record["family"],
                            repetition=repetition,
                            position=position,
                            arm=arm,
                            frozen_program_digest=program.digest,
                            fitted_digest=model.digest,
                            original_fitted_digest=sealed[arm]["fit"][
                                "selected_digest"
                            ],
                            initial_digest=initial.digest,
                            adaptation_dense_mac=receipt["dense_mac_used"],
                            algorithm_cpu_ns=receipt["parent_cpu_ns"],
                            algorithm_wall_ns=receipt["wall_ns"],
                            fit_checkpoint_cpu_ns=receipt["fit_and_checkpoint_cpu_ns"],
                            fit_checkpoint_wall_ns=receipt[
                                "fit_and_checkpoint_wall_ns"
                            ],
                            complete_parent_cpu_ns=cold_parent_cpu_ns,
                            complete_wall_ns=cold_wall_ns,
                            complete_scope="adaptation, checkpoints and one specified cold recovery; resident costs are separate",
                            complete_child_cpu_seconds=(
                                child_after.children_user
                                + child_after.children_system
                                - child_before.children_user
                                - child_before.children_system
                            ),
                            next_use=next_use,
                            resident=warm,
                        )
                    )
        summaries = {}
        for arm in arms:
            rows = [r for r in records if r["arm"] == arm]
            summaries[arm] = dict(
                repeated_measurements=len(rows),
                algorithm_cpu_ms=float(
                    np.mean([r["algorithm_cpu_ns"] / 1e6 for r in rows])
                ),
                fit_checkpoint_cpu_ms=float(
                    np.mean([r["fit_checkpoint_cpu_ns"] / 1e6 for r in rows])
                ),
                complete_parent_cpu_ms=float(
                    np.mean([r["complete_parent_cpu_ns"] / 1e6 for r in rows])
                ),
                complete_child_cpu_ms=float(
                    np.mean([r["complete_child_cpu_seconds"] * 1000 for r in rows])
                ),
                complete_wall_ms=float(
                    np.mean([r["complete_wall_ns"] / 1e6 for r in rows])
                ),
                resident_parent_cpu_ms_per_operation=float(
                    np.mean(
                        [
                            r["resident"]["parent_cpu_ns"]
                            / 1e6
                            / r["resident"]["operations"]
                            for r in rows
                        ]
                    )
                ),
                resident_wall_ms_per_operation=float(
                    np.mean(
                        [
                            r["resident"]["wall_ns"] / 1e6 / r["resident"]["operations"]
                            for r in rows
                        ]
                    )
                ),
            )
        if sources != source_hashes():
            raise RuntimeError("timing source changed during execution")
        result = dict(
            schema="hepta.frozen-program-timing-result.v2",
            status="COMPLETED_COST_REEXECUTION_ONLY",
            records=records,
            summaries=summaries,
            independent_new_tasks=0,
            outer_targets_used_for_selection=False,
            child_cpu_clock="os.times accumulated waited-for child CPU; host clock quantization applies",
            complete_wall_ns=time.perf_counter_ns() - started,
            complete_parent_cpu_ns=time.process_time_ns() - cpu,
            interpretation="descriptive counterbalanced timings on this host; no claimed cross-hardware speedup or new efficacy confirmation",
        )
        write(target, "RESULT.json", result)
        write(
            target,
            "MANIFEST.json",
            {
                str(p.relative_to(target)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(target.rglob("*"))
                if p.is_file()
            },
        )
        return dict(
            status=result["status"],
            measurements=len(records),
            summaries=summaries,
            wall_seconds=result["complete_wall_ns"] / 1e9,
        )
    except Exception:
        write(
            target,
            "FAILED.json",
            dict(status="FAILED_OR_INCOMPLETE", traceback=traceback.format_exc()),
        )
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--rounds", type=int, default=2)
    args = parser.parse_args()
    print(
        json.dumps(run(args.evidence, args.output, rounds=args.rounds), allow_nan=False)
    )
