"""Delayed-feedback MEM/GRU task stream with sequential and atomic joint admission.

Run confirmation on a frozen cloud package. --smoke uses one declared development
case only. Neither pathway modifies old experiments or authorizes native serving.
"""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from .component_types import digest
from .joint_continual_support import (
    StudyOwner,
    combinations,
    initial_pair,
    losses,
    margins,
    panel,
    propose,
    save_pair,
)
from .population_closure import write_json


def select(gate, old, anchor, arm, order, p):
    if (
        arm not in ("sequential", "joint")
        or len(gate) != 4
        or len(old) != 4
        or not np.isfinite(gate + old + [anchor]).all()
    ):
        raise ValueError("gate must be finite")

    def passes(target, source):
        return (
            gate[target] <= gate[source] - p["minimum_gate_improvement"]
            and old[target] <= anchor + p["old_task_tolerance_nll"]
        )

    if arm == "joint":
        return [0, 1] if passes(3, 0) else []
    selected, current = [], 0
    for cell in order:
        target = current | (1 << cell)
        if passes(target, current):
            selected.append(cell)
            current = target
    return selected


def fit_case(p, seed, rho, root):
    root.mkdir()
    warm_start, warm_cpu = time.perf_counter(), time.process_time()
    warm_thread = time.thread_time()
    common = defaultdict(int)
    warm = panel(p, seed, rho, 0, 0, "warmup", p["warmup_rows"])
    initial, receipt = propose(
        initial_pair(p, seed), warm, p, "warmup", common, warmup=True
    )
    old = panel(p, seed, rho, 0, 0, "old", p["gate_rows"])
    anchor = losses(
        sum(margins(initial, old, p, common, "initial_gate")), old["labels"]
    )["nll"]
    warm_cost = dict(
        common,
        wall_seconds=time.perf_counter() - warm_start,
        parent_cpu_seconds=time.process_time() - warm_cpu,
        thread_cpu_seconds=time.thread_time() - warm_thread,
    )
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    arms, sealed, traces = {}, [save_pair(root / "models", "initial", initial)], {}
    for arm in p["arms"]:
        start, cpu = time.perf_counter(), time.process_time()
        thread_cpu = time.thread_time()
        owner = (
            None
            if arm == "frozen"
            else StudyOwner(root / (arm + ".sqlite"), initial, p)
        )
        meter = defaultdict(int) if owner is None else owner.meter
        current, history, rounds, online, events = initial, [], [], [], []
        try:
            for tick, task in enumerate(stream):
                incoming = panel(
                    p, seed, rho, task, tick, "train", p["train_rows"], reveal=False
                )
                online.append(
                    sum(margins(current, incoming, p, meter, "online")).tolist()
                )
                released = tick - p["feedback_delay_batches"]
                if owner is not None and released >= 0:
                    task_before = stream[released]
                    train = panel(
                        p,
                        seed,
                        rho,
                        task_before,
                        released,
                        "train",
                        p["train_rows"],
                        clock=tick,
                    )
                    gate_data = panel(
                        p,
                        seed,
                        rho,
                        task_before,
                        released,
                        "gate",
                        p["gate_rows"],
                        clock=tick,
                    )
                    source, partitions = owner.observe(current, train)
                    candidate, training = propose(
                        source, train, p, f"{arm}:{released}", meter
                    )
                    new_scores = combinations(
                        source, candidate, gate_data, p, meter, "gate"
                    )
                    old_scores = combinations(source, candidate, old, p, meter, "gate")
                    gate = (
                        (np.array(new_scores["nll"]) + old_scores["nll"]) / 2
                    ).tolist()
                    order = [0, 1] if (seed + rho + released) % 2 == 0 else [1, 0]
                    selected = select(gate, old_scores["nll"], anchor, arm, order, p)
                    evaluation = dict(
                        arm=arm,
                        tick=tick,
                        released_batch=released,
                        gate=gate,
                        old=old_scores,
                        current_task=new_scores,
                        anchor=anchor,
                        order=order,
                        selected=selected,
                        gate_data_digest=digest(
                            [
                                gate_data["episodes"].tolist(),
                                gate_data["labels"].tolist(),
                            ]
                        ),
                    )
                    current, adoption = owner.adopt(
                        source, candidate, partitions, selected, evaluation
                    )
                    events.append(
                        dict(
                            evaluation=evaluation, training=training, adoption=adoption
                        )
                    )
                    rounds.append((task_before, source, candidate))
                    for name, pair in (("source", source), ("candidate", candidate)):
                        sealed.append(
                            save_pair(root / "models", f"{arm}-{released}-{name}", pair)
                        )
                if (tick + 1) % p["batches_per_phase"] == 0:
                    history.append(current)
                    sealed.append(
                        save_pair(
                            root / "models", f"{arm}-phase-{len(history)}", current
                        )
                    )
        finally:
            retained = (
                {}
                if owner is None
                else {
                    table: owner.owner.db.execute(
                        f"SELECT count(*) FROM {table}"
                    ).fetchone()[0]
                    for table in (
                        "cells",
                        "intents",
                        "history",
                        "checkpoints",
                        "population_consumed",
                        "group_adoptions",
                    )
                }
            )
            if owner is not None:
                owner.owner.close()
        traces[arm] = dict(
            events=events,
            pre_feedback_margins=online,
            costs=dict(meter),
            retained_owner_rows=retained,
            wall_seconds=time.perf_counter() - start,
            parent_cpu_seconds=time.process_time() - cpu,
            thread_cpu_seconds=time.thread_time() - thread_cpu,
        )
        arms[arm] = dict(history=history, rounds=rounds, online=online, meter=meter)
    write_json(
        root / "TRAINING_TRACE.json",
        dict(
            seed=seed,
            correlation=p["correlations"][rho],
            old_anchor=anchor,
            common_warmup_cost=warm_cost,
            warmup_receipt=receipt,
            arms=traces,
        ),
    )
    return dict(
        seed=seed, rho=rho, initial=initial, arms=arms, models=sealed, root=root
    )


def fit_cases(p, seeds, correlations, root, workers):
    """Parallelize independent cases only; all cases return before confirmation."""
    if type(workers) is not int or workers not in (1, 2):
        raise ValueError("execution workers must be one or two")
    keys = [(seed, rho) for seed in seeds for rho in correlations]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate case identities")

    def fit(key):
        seed, rho = key
        return fit_case(p, seed, rho, root / f"{seed}-{rho}")

    if workers == 1:
        return [fit(key) for key in keys]
    with ThreadPoolExecutor(max_workers=workers) as executor:
        return list(executor.map(fit, keys))


def confirm_case(case, p, seal_path):
    if not seal_path.is_file():
        raise ValueError("all trajectories must be sealed before confirmation")
    sealed = [
        c
        for c in json.loads(seal_path.read_text())["cases"]
        if (c["seed"], c["rho"]) == (case["seed"], case["rho"])
    ]
    if sealed != [dict(seed=case["seed"], rho=case["rho"], models=case["models"])]:
        raise ValueError("sealed trajectory record differs")
    expected = {row["name"]: row for row in case["models"]}
    pairs = [("initial", case["initial"])] + [
        (f"{arm}-phase-{j + 1}", pair)
        for arm, r in case["arms"].items()
        for j, pair in enumerate(r["history"])
    ]
    pairs += [
        (f"{arm}-{j}-{tag}", pair)
        for arm, r in case["arms"].items()
        for j, (_, source, candidate) in enumerate(r["rounds"])
        for tag, pair in (("source", source), ("candidate", candidate))
    ]
    if len(expected) != len(case["models"]) or set(expected) != {
        name for name, _ in pairs
    }:
        raise ValueError("sealed trajectory is incomplete or duplicated")
    for name, pair in pairs:
        if (
            expected[name]["identities"] != [c.identity.digest for c in pair]
            or expected[name]["optimizer_sha256"] != pair[1].kernel.optimizer_sha256
        ):
            raise ValueError("model or optimizer changed after sealing")
    seed, rho, common = case["seed"], case["rho"], defaultdict(int)
    panels = {
        (task, family): panel(
            p,
            seed,
            rho,
            task,
            0,
            "confirmation",
            p["confirmation_rows"],
            family=family,
            sealed=True,
        )
        for task in range(3)
        for family in range(2)
    }
    for (task, family), data in panels.items():
        with (case["root"] / f"confirmation-{task}-{family}.npz").open("xb") as stream:
            np.savez_compressed(
                stream,
                episodes=data["episodes"],
                features=data["features"],
                labels=data["labels"],
            )
    anchors = [
        losses(
            sum(margins(case["initial"], panels[0, f], p, common, "confirmation")),
            panels[0, f]["labels"],
        )["nll"]
        for f in range(2)
    ]
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    delayed_labels = [
        panel(
            p,
            seed,
            rho,
            task,
            tick,
            "train",
            p["train_rows"],
            clock=tick + p["feedback_delay_batches"],
        )["labels"]
        for tick, task in enumerate(stream)
    ]
    result = {}
    for arm, run in case["arms"].items():
        started, cpu = time.perf_counter(), time.process_time()
        rows, phase_means, interaction, online = [], [], [], []
        for phase, pair in enumerate(run["history"]):
            current_rows = []
            for task in sorted(set(p["phases"][: phase + 1])):
                for family in range(2):
                    data = panels[task, family]
                    row = dict(
                        phase=phase,
                        task=task,
                        family=p["confirmation_families"][family],
                        **losses(
                            sum(margins(pair, data, p, run["meter"], "confirmation")),
                            data["labels"],
                        ),
                    )
                    if task == 0:
                        row["old_task_gap"] = row["nll"] - anchors[family]
                    rows.append(row)
                    current_rows.append(row)
            phase_means.append(float(np.mean([r["nll"] for r in current_rows])))
        for index, (task, source, candidate) in enumerate(run["rounds"]):
            for family in range(2):
                interaction.append(
                    dict(
                        release_batch=index,
                        task=task,
                        family=p["confirmation_families"][family],
                        **combinations(
                            source,
                            candidate,
                            panels[task, family],
                            p,
                            run["meter"],
                            "confirmation_interaction",
                        ),
                    )
                )
        for tick, (prediction, target) in enumerate(zip(run["online"], delayed_labels)):
            online.append(
                dict(
                    tick=tick,
                    task=stream[tick],
                    **losses(np.asarray(prediction), target),
                )
            )
        result[arm] = dict(
            primary_nll=float(np.mean(phase_means)),
            phase_nll=phase_means,
            rows=rows,
            prequential=online,
            mean_prequential_nll=float(np.mean([r["nll"] for r in online])),
            interactions=interaction,
            costs=dict(run["meter"]),
            confirmation_wall_seconds=time.perf_counter() - started,
            confirmation_parent_cpu_seconds=time.process_time() - cpu,
        )
    report = dict(
        seed=seed,
        correlation=p["correlations"][rho],
        arms=result,
        shared_confirmation_cost=dict(common),
    )
    write_json(case["root"] / "CONFIRMATION.json", report)
    return report


def run(protocol, output, partition, smoke=False, workers=1):
    p = json.loads(protocol.read_text())
    if p["schema"] != "hepta.joint-continual-protocol.v1" or p["arms"] != [
        "frozen",
        "sequential",
        "joint",
    ]:
        raise ValueError("unsupported frozen design")
    seeds = p["development_seeds"] + p["confirmation_seeds"]
    if len(set(seeds)) != len(seeds) or any(
        type(x) is not int or not 0 <= x < 2**32 for x in seeds
    ):
        raise ValueError("development and confirmation seeds must be distinct")
    if (
        p["flush_pending_feedback"] is not False
        or p["phases"] != [0, 1, 2, 0]
        or p["confirmation_families"] != ["source_gaussian", "shifted_laplace"]
    ):
        raise ValueError("task and feedback conventions differ")
    bounds = dict(
        batches_per_phase=(1, 8),
        episode_length=(2, 32),
        hidden_dim=(1, 32),
        warmup_rows=(1, 128),
        train_rows=(1, 128),
        gate_rows=(1, 128),
        confirmation_rows=(1, 128),
        warmup_steps=(1, 128),
        mem_steps=(1, 128),
        pred_steps=(1, 128),
    )
    if any(
        type(p[k]) is not int or not low <= p[k] <= high
        for k, (low, high) in bounds.items()
    ):
        raise ValueError("study exceeds its frozen work envelope")
    if (
        p["correlations"] != [-0.6, 0.0, 0.6]
        or type(p["feedback_delay_batches"]) is not int
        or not 1 <= p["feedback_delay_batches"] < 4 * p["batches_per_phase"]
    ):
        raise ValueError("invalid correlation or feedback design")
    if any(
        type(p[k]) not in (int, float) or not np.isfinite(p[k]) or p[k] <= 0
        for k in (
            "mem_learning_rate",
            "pred_learning_rate",
            "gradient_clip",
            "old_task_tolerance_nll",
            "minimum_gate_improvement",
        )
    ):
        raise ValueError("finite positive training and gate parameters required")
    if smoke and partition != "development":
        raise ValueError("smoke cannot use confirmation seeds")
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    scripts = Path(__file__).resolve().parents[1]
    source = {
        str(f.relative_to(scripts)): hashlib.sha256(f.read_bytes()).hexdigest()
        for package in ("hepta_cells", "hepta_pred1")
        for f in sorted((scripts / package).glob("*.py"))
    }
    selected_seeds = p[partition + "_seeds"][:1] if smoke else p[partition + "_seeds"]
    correlations = [1] if smoke else list(range(len(p["correlations"])))
    write_json(
        root / "PROTOCOL.json",
        dict(
            protocol=p,
            protocol_sha256=hashlib.sha256(protocol.read_bytes()).hexdigest(),
            source_sha256=source,
            partition=partition,
            smoke=smoke,
            python=platform.python_version(),
            numpy=np.__version__,
            confirmation_generated=False,
            seeds=selected_seeds,
            correlation_indices=correlations,
            execution_workers=workers,
        ),
    )
    start, cpu = time.perf_counter(), time.process_time()
    try:
        cases = fit_cases(p, selected_seeds, correlations, root, workers)
        seal = root / "SEALED_MODELS.json"
        write_json(
            seal,
            dict(
                cases=[
                    dict(seed=c["seed"], rho=c["rho"], models=c["models"])
                    for c in cases
                ],
                confirmation_generated=False,
            ),
        )
        reports = [confirm_case(case, p, seal) for case in cases]
        aggregate = []
        for seed in selected_seeds:
            values = {
                arm: float(
                    np.mean(
                        [
                            r["arms"][arm]["primary_nll"]
                            for r in reports
                            if r["seed"] == seed
                        ]
                    )
                )
                for arm in p["arms"]
            }
            aggregate.append(
                dict(
                    seed=seed,
                    arms=values,
                    joint_minus_sequential=values["joint"] - values["sequential"],
                )
            )
        current_source = {
            str(f.relative_to(scripts)): hashlib.sha256(f.read_bytes()).hexdigest()
            for package in ("hepta_cells", "hepta_pred1")
            for f in sorted((scripts / package).glob("*.py"))
        }
        if current_source != source:
            raise ValueError("source files changed during the frozen run")
        result = dict(
            status="COMPLETED_DESCRIPTIVE",
            partition=partition,
            smoke=smoke,
            seed_groups=len(aggregate),
            seed_aggregates=aggregate,
            primary_mean_delta=float(
                np.mean([r["joint_minus_sequential"] for r in aggregate])
            ),
            inferential_claims=False,
            rsi_claim=False,
            native_adoption=False,
            wall_seconds=time.perf_counter() - start,
            parent_cpu_seconds=time.process_time() - cpu,
            execution_workers=workers,
            cpu_accounting="top-level process CPU is aggregate; per-case/arm process-clock spans overlap when workers=2; thread CPU is separate",
            cost_scope=p["cost_scope"],
            scope=p["scope"],
        )
        write_json(root / "RESULT.json", result)
        return result
    except Exception as error:
        write_json(
            root / "FAILED.json",
            dict(
                error=f"{type(error).__name__}: {error}",
                receipt=getattr(error, "receipt", None),
                wall_seconds=time.perf_counter() - start,
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--partition", choices=("development", "confirmation"), required=True
    )
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.protocol, args.output, args.partition, args.smoke, args.workers),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
