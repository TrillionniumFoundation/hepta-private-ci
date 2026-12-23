"""Prospective paired API timing; qualification and explicit GO come first."""
import time

from records import array_trace_arrays, scalar_trace_arrays
from vjp_cases import attempt
from vjp_records import adjoint_arrays, bridge_arrays, compare, make_seeds, scalar_vjp


def timed(call):
    wall, cpu = time.perf_counter(), time.process_time()
    value, error = attempt(call)
    return value, error, dict(wall_seconds=time.perf_counter() - wall,
                             cpu_seconds=time.process_time() - cpu)


def one_pair(context, store, case, weights, body, n, mode, scalar_first):
    x, target, label = context.x[:n], context.target[:n], context.label[:n]
    if mode == "pullback_only_reused_trace":
        reference_forward = context.scalar.forward(weights, body, x, 4)
        candidate_forward = context.candidate.forward(weights, body, x, 4)
        seeds = make_seeds(4, n)
        calls = dict(reference=lambda: scalar_vjp(context, reference_forward.traces, seeds),
                     candidate=lambda: context.vjp.pullback(candidate_forward.trace, **seeds))
    else:
        calls = dict(reference=lambda: context.scalar.loss_and_grad(weights, body, x, target, label, 4),
                     candidate=lambda: context.vjp.loss_and_grad(weights, body, x, target, label, 4))
    outputs = {}
    order = ("reference", "candidate") if scalar_first else ("candidate", "reference")
    for name in order:
        outputs[name] = timed(calls[name])
    arrays = {}
    for name, (value, error, _) in outputs.items():
        if error:
            arrays[name] = {}
        elif mode == "pullback_only_reused_trace":
            arrays[name] = value[0] if name == "reference" else adjoint_arrays(value)
        else:
            arrays[name] = bridge_arrays(value)
    if mode == "pullback_only_reused_trace":
        store.pair(case + "/forward", scalar_trace_arrays(reference_forward.traces), array_trace_arrays(candidate_forward.trace))
        store.pair(case + "/seeds", seeds, {})
    store.pair(case + "/derivative", arrays["reference"], arrays["candidate"])
    tolerance = context.vjp_protocol["tolerances"]["original_forward" if mode == "pullback_only_reused_trace" else "bridge"]
    comparison = compare(arrays["reference"], arrays["candidate"], tolerance,
                         aggregate=mode == "pullback_only_reused_trace")
    return dict(case=case, batch_size=n, mode=mode, order=list(order), comparison=comparison,
        passed=comparison["passed"] and all(error is None for _, error, _ in outputs.values()),
        timings={name: value[2] for name, value in outputs.items()},
        errors={name: value[1] for name, value in outputs.items() if value[1]})


def benchmark(context, store, report_progress=None):
    specification = context.vjp_protocol["performance"]
    warmup, pairs = [], []
    for mode_index, mode in enumerate(specification["modes"]):
        for seed_index, seed in enumerate(specification["seeds"]):
            for arm_index, arm in enumerate(specification["arms"]):
                weights, body = context.models[seed, arm, 4]
                prefix = f"benchmark/{mode}/{seed}/{arm}"
                warmup.append(one_pair(context, store, prefix + "/warmup", weights, body, 4, mode,
                                       (seed_index + arm_index + mode_index) % 2 == 0))
                for round_index in range(specification["rounds"]):
                    for batch_index, n in enumerate(specification["batch_sizes"]):
                        first = (round_index + seed_index + arm_index + batch_index + mode_index) % 2 == 0
                        case = prefix + f"/round_{round_index}/batch_{n}"
                        pairs.append(one_pair(context, store, case, weights, body, n, mode, first))
                if report_progress:
                    report_progress(dict(section="benchmark", mode=mode, completed_pairs=len(pairs)))
    summaries = []
    for mode in specification["modes"]:
        for n in specification["batch_sizes"]:
            selected = [item for item in pairs if item["mode"] == mode and item["batch_size"] == n]
            totals = {name: sum(item["timings"][name]["wall_seconds"] for item in selected)
                      for name in ("reference", "candidate")}
            summaries.append(dict(mode=mode, batch_size=n, pair_count=len(selected), wall_totals=totals,
                reference_to_candidate_ratio=totals["reference"] / totals["candidate"],
                candidate_relative_wall_change=totals["candidate"] / totals["reference"] - 1))
    return dict(passed=len(pairs) == 108 and len(warmup) == 12
        and all(item["passed"] for item in pairs + warmup), warmup=warmup, pairs=pairs, summaries=summaries,
        scope="Complete first-order APIs, including validation and immutable outputs. No optimizer or training throughput measurement.")
