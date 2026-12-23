"""Prespecified paired forward timings; equality work is outside timed calls."""
import time
import numpy as np
from records import batch_arrays, compare_arrays


def timed_call(implementation, weights, body, x):
    output, error = None, None
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        output = implementation.forward(weights, body, x, steps=4)
    except Exception as failure:
        error = dict(type=type(failure).__name__, message=str(failure))
    cpu_end, wall_end = time.process_time_ns(), time.perf_counter_ns()
    return output, dict(wall_ns=wall_end-wall, cpu_ns=cpu_end-cpu, error=error)


def evaluate_pair(context, store, case, weights, body, x, order):
    outputs, timings, arrays = {}, {}, {}
    implementations = dict(reference=context.scalar, candidate=context.candidate)
    for name in order:
        outputs[name], timings[name] = timed_call(implementations[name], weights, body, x)
    # Neither comparison, packing nor serialization occurs between the paired timers.
    for name, output in outputs.items():
        arrays[name] = {} if output is None else batch_arrays(output, name == "reference")
    comparison = compare_arrays(arrays["reference"], arrays["candidate"], context.protocol["tolerances"])
    passed = comparison["passed"] and all(t["error"] is None for t in timings.values())
    if all(v is not None for v in outputs.values()):
        a, b = outputs["reference"], outputs["candidate"]
        work_equal = all(a.work[k] == b.work[k] for k in a.work)
        passed &= work_equal
    else:
        work_equal = False
    final = {}
    for name, values in arrays.items():
        final[name] = ({k: values[k] for k in ("hidden", "latent", "probabilities", "image")}
                       if values else {})
        if values:
            final[name]["terminal"] = values["states"][-1]
    store.pair(case+"/final", final["reference"], final["candidate"])
    if not passed:
        store.pair(case+"/failed_full_trace", arrays["reference"], arrays["candidate"])
    return dict(case=case, order=order, timings=timings, comparison=comparison,
                logical_work_equal=work_equal, passed=bool(passed), rows=len(x))


def benchmark(context, store):
    spec = context.protocol["performance"]
    records, warmup, warmed = [], [], set()
    for repeat in range(spec["rounds"]):
        for si, seed in enumerate(spec["seeds"]):
            for ai, arm in enumerate(spec["arms"]):
                weights, body = context.models[seed, arm, spec["epoch"]]
                if (seed, arm) not in warmed:
                    order = ["reference", "candidate"] if (si+ai) % 2 == 0 else ["candidate", "reference"]
                    warmup.append(evaluate_pair(context, store, f"warmup/{seed}/{arm}",
                                                weights, body, context.x[:4], order))
                    warmed.add((seed, arm))
                for bi, batch in enumerate(spec["batch_sizes"]):
                    order = (["reference", "candidate"] if (repeat+si+ai+bi) % 2 == 0
                             else ["candidate", "reference"])
                    row = evaluate_pair(context, store, f"timed/round_{repeat}/{seed}/{arm}/batch_{batch}",
                                        weights, body, context.x[:batch], order)
                    row.update(round=repeat, seed=seed, arm=arm, batch_size=batch)
                    records.append(row)
    summary = []
    for batch in spec["batch_sizes"]:
        rows = [r for r in records if r["batch_size"] == batch]
        totals = {name: sum(r["timings"][name]["wall_ns"] for r in rows)/1e9
                  for name in ("reference", "candidate")}
        count = sum(r["rows"] for r in rows)
        summary.append(dict(batch_size=batch, paired_calls=len(rows), rows_per_implementation=count,
            total_wall_seconds=totals,
            mean_ms_per_row={k: v/count*1000 for k, v in totals.items()},
            reference_over_candidate_factor=totals["reference"]/totals["candidate"],
            candidate_wall_change_fraction=totals["candidate"]/totals["reference"]-1,
            all_pairs_passed=all(r["passed"] for r in rows)))
    return dict(passed=all(r["passed"] for r in records+warmup),
                timed_pair_count=len(records), warmup_pair_count=len(warmup),
                summary=summary, timed=records, warmup=warmup,
                scope="These full-trace forward implementations, fixed inputs/models and this CPU process; no VJP/training speed or all-domain numerical-equivalence claim.")
