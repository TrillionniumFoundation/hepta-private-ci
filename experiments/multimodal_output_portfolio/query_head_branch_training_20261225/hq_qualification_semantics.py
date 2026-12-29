"""Complete law, original word comparison and immutable-baseline checks."""
import math
import numpy as np
from hq_dependencies import ETA, ScoreSupport, TICKS
from hq_objective import atoms, evaluate
from hq_reference import load_array


def law(value, store, label):
    rows = atoms(value)
    store.arrays(label+"_complete_atoms", {"atoms": rows})
    masses = [math.fsum(float(x[4]) for x in rows if x[0] == i) for i in (0, 1)]
    independent = -math.log(math.fsum(float(x[4])*math.exp(-ETA*float(x[6])) for x in rows)/2)/ETA
    record = {"rows": len(rows), "masses": masses, "independent_ce": independent,
              "value": value.external_value, "error": abs(independent-value.external_value),
              "path_work": sorted(set(float(x) for x in rows[:, 5]))}
    store.event("complete_law_before_assert", label=label, record=record)
    if max(abs(x-1) for x in masses) > 3e-14 or record["error"] > 3e-14:
        raise AssertionError("The full categorical/continuous joint law differs")
    return record


def reference(query, baseline, root, index, store):
    cache = query.generation.cache
    traces, records = (cache.parent.trace, *cache.traces), []
    for name, trace in zip(("parent", "child0", "child1"), traces):
        for tick in range(TICKS+1):
            key = name+"_"+("initial" if tick == 0 else str(tick-1))
            original = load_array(root, index["members"][key], "state")
            actual = trace.state(tick).flat()
            store.arrays("old_trace_"+name+"_"+str(tick), {"original": original, "derived_anchor": actual})
            scale = np.maximum(1., np.maximum(np.abs(original), np.abs(actual)))
            error = float(np.max(np.abs(original-actual)/scale))
            same = int(np.count_nonzero(original.view(np.uint64) == actual.view(np.uint64)))
            row = {"name": name, "tick": tick, "coordinates": actual.size,
                   "same_words": same, "max_scaled_error": error}
            store.event("old_trace_before_assert", record=row)
            records.append(row)
            if error > 3e-13:
                raise AssertionError("The derived full400 trace exceeds the frozen comparison gate")
    for label, actual in (("stop", baseline.generation.outputs[0]),
            ("child0", query.generation.outputs[0]), ("child1", query.generation.outputs[1])):
        original = load_array(root, index["members"]["head_"+label], "typed_head")
        store.arrays("old_head_"+label, {"original": original, "derived_anchor": actual})
        error = float(np.max(np.abs(original-actual)/np.maximum(1., np.maximum(abs(original), abs(actual)))))
        row = {"name": label, "coordinates": actual.size,
               "same_words": int(np.count_nonzero(original.view(np.uint64) == actual.view(np.uint64))),
               "max_scaled_error": error}
        store.event("old_head_before_assert", record=row)
        records.append(row)
        if error > 3e-13:
            raise AssertionError("The derived initial head exceeds the frozen comparison gate")
    return {"records": records, "original_parameter_identity_recovered": False,
            "scope": "output/state word comparison, not equal unavailable parameter words"}


def run(baseline, initial_query, initial_static, centers, support, store, new_ledger, hard_reference):
    owner = baseline.generation.cache.anchor
    record = {"head_copy_equal": all(x.tobytes() == y.tobytes() for x, y in (
        (initial_query.generation.head.weight, owner.model["head_w"]),
        (initial_query.generation.head.bias, owner.model["head_b"]),
        (initial_static.generation.head.weight, owner.model["head_w"]),
        (initial_static.generation.head.bias, owner.model["head_b"]))),
        "static_initial_output_equal": baseline.generation.outputs[0].tobytes() == initial_static.generation.outputs[0].tobytes(),
        "static_initial_values_equal": baseline.external_value == initial_static.external_value,
        "anchor_seal": owner.seal, "baseline_head_seal": baseline.generation.head.seal,
        "actual_bare_ce": baseline.external_value, "original_hard_ce": hard_reference,
        "actual_bare_initially_feasible": baseline.external_value >= hard_reference}
    laws = {name: law(value, store, name) for name, value in
            (("baseline", baseline), ("query", initial_query), ("static", initial_static))}
    for name, old in (("query", initial_query), ("static", initial_static)):
        center = centers[name]
        record[name+"_same_cache"] = center.generation.cache is old.generation.cache
        record[name+"_changed_output"] = any(not np.array_equal(x, y) for x, y in
                                             zip(center.generation.outputs, old.generation.outputs))
    store.event("branch_isolation_before_assert", record=record)
    if not all(record[name] for name in ("head_copy_equal", "static_initial_output_equal",
            "static_initial_values_equal", "query_same_cache", "query_changed_output",
            "static_same_cache", "static_changed_output")):
        raise AssertionError("A copied or trained head changed the wrong branch")
    changed = ScoreSupport((2, 5, 8), 1-support.missing_images)
    local = new_ledger("target_only_score")
    seal = initial_query.generation.seal
    other = evaluate(initial_query.generation, changed, local)
    store.event("target_only_return_before_assert", old_seal=seal, new_seal=initial_query.generation.seal,
        original=initial_query.external_value, changed=other.external_value,
        entered=local.entered, completed=local.completed)
    if initial_query.generation.seal != seal or local.completed != {"terminal": 2, "implicit": 2}:
        raise AssertionError("Target values entered the physical generator")
    return {"laws": laws, "isolation": record, "target_only_scoring": True}
