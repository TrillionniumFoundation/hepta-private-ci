"""Four actual continual trajectories, including an ordinary four-mask argmin.

The independent v2 protocol fixes new seeds and joint-minus-enumeration primary.
The original v1 study/protocol/results are neither edited nor reinterpreted.
"""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform

import numpy as np

from .component_types import digest
from .joint_continual_evidence_v2 import (
    PanelArchive,
    aggregate,
    clock,
    clock_sources,
    elapsed,
    save_model_pair,
    seal_fit,
    sha,
    validate_protocol,
    verify_fit,
)
from .joint_continual_selection_v2 import StudyOwnerV2, decide
from .joint_continual_study import confirm_case
from .joint_continual_support import (
    combinations,
    costs,
    initial_pair,
    losses,
    margins,
    panel,
    propose,
)
from .population_closure import write_json


def training_costs(p, rows, warmup=False):
    c = costs(p, rows)
    ms, ps = (
        (p["warmup_steps"], p["warmup_steps"])
        if warmup
        else (p["mem_steps"], p["pred_steps"])
    )
    return dict(
        mem_dense_mac=(2 * ms + 2) * c["mem_forward"],
        pred_dense_mac=ps * c["pred_step"],
    )


def fit_case(p, seed, rho, root):
    root.mkdir()
    archive = PanelArchive(root / "fit-panels", p, "fit")
    warm_start, common = clock(), defaultdict(int)
    warm = panel(p, seed, rho, 0, 0, "warmup", p["warmup_rows"])
    archive.retain("warmup", warm, logical_tick=-1, arm="shared")
    prewarmup = initial_pair(p, seed)
    prewarmup_model = save_model_pair(root / "warmup-model", "prewarmup", prewarmup)
    initial, receipt = propose(prewarmup, warm, p, "warmup", common, warmup=True)
    old = panel(p, seed, rho, 0, 0, "old", p["gate_rows"])
    archive.retain("old", old, logical_tick=-1, arm="shared")
    anchor = losses(
        sum(margins(initial, old, p, common, "initial_gate")), old["labels"]
    )["nll"]
    warm_timing = elapsed(warm_start)
    warm_cost = dict(
        common,
        wall_seconds=warm_timing["wall_seconds"],
        parent_cpu_seconds=warm_timing["process_cpu_seconds"],
        thread_cpu_seconds=warm_timing["thread_cpu_seconds"],
    )
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    arms, sealed, traces = (
        {},
        [save_model_pair(root / "models", "initial", initial)],
        {},
    )
    for arm in p["arms"]:
        started = clock()
        owner = (
            None
            if arm == "frozen"
            else StudyOwnerV2(root / (arm + ".sqlite"), initial, p)
        )
        meter = defaultdict(int) if owner is None else owner.meter
        current, history, rounds, online, events = initial, [], [], [], []
        try:
            for tick, task in enumerate(stream):
                incoming = panel(
                    p, seed, rho, task, tick, "train", p["train_rows"], reveal=False
                )
                archive.retain(f"incoming-{tick}", incoming, logical_tick=tick, arm=arm)
                online.append(
                    sum(margins(current, incoming, p, meter, "online")).tolist()
                )
                released = tick - p["feedback_delay_batches"]
                if owner is not None and released >= 0:
                    round_clocks, before_cost = dict(start=clock()), dict(meter)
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
                    train_ref = archive.retain(
                        f"train-{released}", train, logical_tick=tick, arm=arm
                    )
                    gate_ref = archive.retain(
                        f"gate-{released}", gate_data, logical_tick=tick, arm=arm
                    )
                    source, partitions = owner.observe(current, train)
                    round_clocks["observed"] = clock()
                    candidate, training = propose(
                        source, train, p, f"{arm}:{released}", meter
                    )
                    round_clocks["proposed"] = clock()
                    new_scores = combinations(
                        source, candidate, gate_data, p, meter, "gate"
                    )
                    old_scores = combinations(source, candidate, old, p, meter, "gate")
                    gate = (
                        (np.array(new_scores["nll"]) + old_scores["nll"]) / 2
                    ).tolist()
                    order = [0, 1] if (seed + rho + released) % 2 == 0 else [1, 0]
                    selection = decide(gate, old_scores["nll"], anchor, arm, order, p)
                    round_clocks["scored"] = clock()
                    evaluation = dict(
                        arm=arm,
                        selection_policy=arm,
                        tick=tick,
                        released_batch=released,
                        gate=gate,
                        old=old_scores,
                        current_task=new_scores,
                        anchor=anchor,
                        order=order,
                        selected=selection["selected"],
                        selection=selection,
                        source_identities=[c.identity.digest for c in source],
                        candidate_identities=[c.identity.digest for c in candidate],
                        source_population_digest=owner.owner.population_snapshot()[
                            "digest"
                        ],
                        train_panel=train_ref,
                        gate_panel=gate_ref,
                    )
                    current, adoption = owner.adopt_selected(
                        source, candidate, partitions, evaluation
                    )
                    round_clocks["adopted"] = clock()
                    rounds.append((task_before, source, candidate))
                    for name, pair in (("source", source), ("candidate", candidate)):
                        sealed.append(
                            save_model_pair(
                                root / "models", f"{arm}-{released}-{name}", pair
                            )
                        )
                    round_clocks["models_saved"] = clock()
                    c = costs(p, p["gate_rows"])
                    events.append(
                        dict(
                            evaluation=evaluation,
                            training=training,
                            adoption=adoption,
                            clocks=round_clocks,
                            cost_delta={
                                k: value - before_cost.get(k, 0)
                                for k, value in meter.items()
                            },
                            training_operator_costs=training_costs(p, p["train_rows"]),
                            gate_operator_costs=dict(
                                mem_dense_mac=4 * c["mem_forward"],
                                pred_dense_mac=4 * c["pred_forward"],
                            ),
                        )
                    )
                if (tick + 1) % p["batches_per_phase"] == 0:
                    history.append(current)
                    sealed.append(
                        save_model_pair(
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
        timing = elapsed(started)
        traces[arm] = dict(
            events=events,
            pre_feedback_margins=online,
            costs=dict(meter),
            retained_owner_rows=retained,
            clocks=timing,
            wall_seconds=timing["wall_seconds"],
            parent_cpu_seconds=timing["process_cpu_seconds"],
            thread_cpu_seconds=timing["thread_cpu_seconds"],
        )
        arms[arm] = dict(history=history, rounds=rounds, online=online, meter=meter)
    batches = len(stream)
    expected = (
        ["warmup", "old"]
        + [f"incoming-{b}" for b in range(batches)]
        + [
            f"{role}-{b}"
            for role in ("train", "gate")
            for b in range(batches - p["feedback_delay_batches"])
        ]
    )
    panel_index = archive.finish(expected)
    write_json(
        root / "TRAINING_TRACE.json",
        dict(
            seed=seed,
            correlation=p["correlations"][rho],
            old_anchor=anchor,
            common_warmup_cost=warm_cost,
            warmup_receipt=receipt,
            warmup_operator_costs=training_costs(p, p["warmup_rows"], True),
            prewarmup_model=prewarmup_model,
            warmup_clocks=warm_timing,
            fit_panel_index=panel_index,
            clock_sources=clock_sources(),
            arms=traces,
        ),
    )
    return dict(
        seed=seed,
        rho=rho,
        initial=initial,
        arms=arms,
        models=sealed,
        root=root,
        fit_evidence_sha256=seal_fit(root),
    )


def fit_cases(p, seeds, correlations, root, workers):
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


def confirm_retained(case, p, seal):
    # The original scorer checks every in-memory model and optimizer against the
    # all-case seal before it generates any confirmation labels.
    record = json.loads(seal.read_text())
    matching = [
        row
        for row in record["fit_artifacts"]
        if (row["seed"], row["rho"]) == (case["seed"], case["rho"])
    ]
    if record["protocol_digest"] != digest(p) or matching != [
        dict(seed=case["seed"], rho=case["rho"], sha256=case["fit_evidence_sha256"])
    ]:
        raise ValueError("all-model seal differs from the fit artifacts or protocol")
    verify_fit(case)
    report = confirm_case(case, p, seal)
    after = PanelArchive(case["root"] / "postseal-panels", p, "postseal")
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    for tick, task in enumerate(stream):
        deadline = tick + p["feedback_delay_batches"]
        data = panel(
            p,
            case["seed"],
            case["rho"],
            task,
            tick,
            "train",
            p["train_rows"],
            clock=deadline,
        )
        after.retain(
            f"prequential-{tick}",
            data,
            logical_tick=deadline,
            arm="scoring-only-never-fit",
            sealed_sha256=sha(seal),
        )
    after.finish([f"prequential-{tick}" for tick in range(len(stream))])
    return report


def source_hashes():
    scripts = Path(__file__).resolve().parents[1]
    return {
        str(path.relative_to(scripts)): sha(path)
        for package in ("hepta_cells", "hepta_pred1")
        for path in sorted((scripts / package).glob("*.py"))
    }


def run(protocol, output, partition, smoke=False, workers=1):
    p = json.loads(protocol.read_text())
    validate_protocol(p)
    if partition not in ("development", "confirmation") or (
        smoke and partition != "development"
    ):
        raise ValueError("smoke is restricted to the development partition")
    if type(workers) is not int or workers not in (1, 2):
        raise ValueError("execution workers must be one or two")
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    source = source_hashes()
    seeds = p[partition + "_seeds"][:1] if smoke else p[partition + "_seeds"]
    correlations = [1] if smoke else list(range(len(p["correlations"])))
    write_json(
        root / "PROTOCOL.json",
        dict(
            protocol=p,
            protocol_sha256=sha(protocol),
            source_sha256=source,
            partition=partition,
            smoke=smoke,
            python=platform.python_version(),
            numpy=np.__version__,
            confirmation_generated=False,
            seeds=seeds,
            correlation_indices=correlations,
            execution_workers=workers,
            clock_sources=clock_sources(),
        ),
    )
    started = clock()
    try:
        cases = fit_cases(p, seeds, correlations, root, workers)
        seal = root / "SEALED_MODELS.json"
        write_json(
            seal,
            dict(
                cases=[
                    dict(seed=c["seed"], rho=c["rho"], models=c["models"])
                    for c in cases
                ],
                fit_artifacts=[
                    dict(seed=c["seed"], rho=c["rho"], sha256=c["fit_evidence_sha256"])
                    for c in cases
                ],
                protocol_sha256=sha(protocol),
                protocol_digest=digest(p),
                confirmation_generated=False,
                clocks=clock(),
            ),
        )
        for case in cases:
            verify_fit(case)
        if source_hashes() != source:
            raise ValueError("source files changed before confirmation generation")
        reports = [confirm_retained(case, p, seal) for case in cases]
        summary = aggregate(reports, seeds, correlations, p)
        if source_hashes() != source:
            raise ValueError("source files changed during the frozen run")
        timing = elapsed(started)
        result = dict(
            schema="hepta.joint-continual-result.v2",
            status="COMPLETED_DESCRIPTIVE",
            partition=partition,
            smoke=smoke,
            total_cases=len(cases),
            seed_groups=len(summary),
            primary_comparison=p["primary_comparison"],
            seed_aggregates=summary,
            primary_mean_delta=float(
                np.mean([r["joint_minus_enumeration"] for r in summary])
            ),
            denominators=dict(
                sampling_unit="seed",
                correlation_count=len(correlations),
                phase_count=len(p["phases"]),
                introduced_task_counts=[
                    len(set(p["phases"][: j + 1])) for j in range(len(p["phases"]))
                ],
                family_count=len(p["confirmation_families"]),
                arm_count=len(p["arms"]),
            ),
            inferential_claims=False,
            rsi_claim=False,
            native_adoption=False,
            wall_seconds=timing["wall_seconds"],
            parent_cpu_seconds=timing["process_cpu_seconds"],
            thread_cpu_seconds=timing["thread_cpu_seconds"],
            clocks=timing,
            execution_workers=workers,
            cpu_accounting=clock_sources()["cpu_scope"],
            data_scope="fit arrays and released-label clocks retained; pending labels used only for post-seal prequential scoring; all four actual trajectories sealed before confirmation",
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
                clocks=elapsed(started),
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
