"""No-coupling, saved-trace composition and input/configuration rejection."""
from dataclasses import replace
from types import SimpleNamespace
import numpy as np

from records import array_trace_arrays, immutable_arrays
from vjp_cases import attempt
from vjp_records import (adjoint_arrays, compare, freeze, make_seeds, seed_slice,
                         trace_fingerprint, trace_slice)


def combined_rows(parts):
    result = {}
    for name in parts[0]:
        if name.startswith("parameters/"):
            result[name] = sum(p[name] for p in parts)
        else:
            result[name] = np.concatenate([p[name] for p in parts], axis=1 if name == "inputs" else 0)
    return result


def combined_time(early, late):
    result = dict(initial=early["initial"], inputs=np.concatenate((early["inputs"], late["inputs"])))
    for name in early:
        if name.startswith(("per_sample/", "parameters/")):
            result[name] = early[name] + late[name]
    return result


def check_pair(context, store, case, expected, actual, error=None, exact=False):
    actual = {} if actual is None else actual
    store.pair(case, expected, actual)
    result = compare(expected, actual, context.vjp_protocol["tolerances"]["same_trace"], aggregate=True)
    if exact:
        result["byte_identity"] = (set(expected) == set(actual) and all(
            a.dtype == actual[name].dtype and a.shape == actual[name].shape
            and a.tobytes() == actual[name].tobytes() for name, a in expected.items()))
        result["passed"] &= result["byte_identity"]
    result.update(case=case, error=error)
    result["passed"] &= error is None
    return result


def one_model(context, store, key, weights, body):
    prefix = "structure/" + "/".join(map(str, key))
    trace = context.candidate.forward(weights, body, context.x[:4], 4).trace
    before = trace_fingerprint(trace)
    store.pair(prefix + "/forward", {}, array_trace_arrays(trace))
    seeds = make_seeds(4, 4)
    store.pair(prefix + "/seeds", seeds, {})
    baseline = context.vjp.pullback(trace, **seeds)
    expected = adjoint_arrays(baseline)
    results = []
    again, error = attempt(lambda: adjoint_arrays(context.vjp.pullback(trace, **seeds)))
    results.append(check_pair(context, store, prefix + "/repeat", expected, again, error, exact=True))
    zeros, error = attempt(lambda: adjoint_arrays(context.vjp.pullback(trace)))
    zero_expected = {k: np.zeros_like(v) for k, v in expected.items()}
    zero_result = check_pair(context, store, prefix + "/zero_seed", zero_expected, zeros, error)
    zero_result["exact_zero"] = zeros is not None and all(np.all(v == 0) for v in zeros.values())
    zero_result["passed"] &= zero_result["exact_zero"]
    results.append(zero_result)
    sparse_seeds = {k: np.zeros_like(v) for k, v in seeds.items()}
    sparse_seeds["terminal"][1] = seeds["terminal"][1]
    for name in ("margin", "channels"):
        sparse_seeds[name][:, 1] = seeds[name][:, 1]
    store.pair(prefix + "/row1_seeds", sparse_seeds, {})
    sparse, error = attempt(lambda: adjoint_arrays(context.vjp.pullback(trace, **sparse_seeds)))
    sparse_expected = {k: np.zeros_like(v) for k, v in expected.items()}
    for name in expected:
        if name.startswith("parameters/"):
            sparse_expected[name] = expected["per_sample/" + name.split("/", 1)[1]][1]
        elif name == "inputs":
            sparse_expected[name][:, 1] = expected[name][:, 1]
        else:
            sparse_expected[name][1] = expected[name][1]
    check = check_pair(context, store, prefix + "/row1_only", sparse_expected, sparse, error)
    check["unseeded_rows_exact_zero"] = sparse is not None and all(
        np.all(value[:, [0, 2, 3]] == 0) if name == "inputs" else np.all(value[[0, 2, 3]] == 0)
        for name, value in sparse.items() if not name.startswith("parameters/"))
    check["passed"] &= check["unseeded_rows_exact_zero"]
    results.append(check)
    reversed_trace = trace_slice(trace, rows=[3, 2, 1, 0])
    reversed_seeds = seed_slice(seeds, rows=[3, 2, 1, 0])
    store.pair(prefix + "/reversed_forward", {}, array_trace_arrays(reversed_trace))
    store.pair(prefix + "/reversed_seeds", reversed_seeds, {})
    reversed_raw, error = attempt(lambda: adjoint_arrays(context.vjp.pullback(reversed_trace, **reversed_seeds)))
    store.pair(prefix + "/reversed_raw", {}, reversed_raw or {})
    restored = None if reversed_raw is None else {name: (value if name.startswith("parameters/")
        else np.flip(value, axis=1 if name == "inputs" else 0)) for name, value in reversed_raw.items()}
    results.append(check_pair(context, store, prefix + "/permutation", expected, restored, error))
    row_parts, row_errors = [], []
    for index, rows in enumerate(([0, 1], [2, 3])):
        part_trace, part_seeds = trace_slice(trace, rows=rows), seed_slice(seeds, rows=rows)
        store.pair(prefix + f"/row_split_{index}/forward", {}, array_trace_arrays(part_trace))
        store.pair(prefix + f"/row_split_{index}/seeds", part_seeds, {})
        value, error = attempt(lambda: adjoint_arrays(context.vjp.pullback(part_trace, **part_seeds)))
        store.pair(prefix + f"/row_split_{index}/adjoint", {}, value or {})
        row_parts.append(value); row_errors.append(error)
    combined = combined_rows(row_parts) if not any(row_errors) else None
    results.append(check_pair(context, store, prefix + "/row_composition", expected, combined,
                              next((error for error in row_errors if error), None)))
    late_trace, early_trace = trace_slice(trace, start=2), trace_slice(trace, stop=2)
    late_seeds = seed_slice(seeds, start=2)
    store.pair(prefix + "/late_forward", {}, array_trace_arrays(late_trace))
    store.pair(prefix + "/early_forward", {}, array_trace_arrays(early_trace))
    store.pair(prefix + "/late_seeds", late_seeds, {})
    late, late_error = attempt(lambda: context.vjp.pullback(late_trace, **late_seeds))
    early, early_error = None, None
    if late is not None:
        early_seeds = seed_slice(seeds, stop=2, terminal=late.initial)
        store.pair(prefix + "/early_seeds", early_seeds, {})
        early, early_error = attempt(lambda: context.vjp.pullback(early_trace, **early_seeds))
    late_arrays = adjoint_arrays(late) if late is not None else {}
    early_arrays = adjoint_arrays(early) if early is not None else {}
    store.pair(prefix + "/late_adjoint", {}, late_arrays)
    store.pair(prefix + "/early_adjoint", {}, early_arrays)
    combined = combined_time(early_arrays, late_arrays) if early is not None and late is not None else None
    results.append(check_pair(context, store, prefix + "/time_composition", expected, combined, late_error or early_error))
    zero_trace = trace_slice(trace, stop=0)
    store.pair(prefix + "/zero_time_forward", {}, array_trace_arrays(zero_trace))
    empty_seeds = seed_slice(seeds, stop=0)
    zero_time, error = attempt(lambda: adjoint_arrays(context.vjp.pullback(zero_trace, **empty_seeds)))
    time_expected = {name: np.zeros_like(value) for name, value in expected.items()}
    time_expected.update(initial=seeds["terminal"], inputs=np.empty((0, 4, 1), np.float64))
    results.append(check_pair(context, store, prefix + "/zero_time", time_expected, zero_time, error))
    exact_time = zero_time is not None and np.array_equal(zero_time["initial"], seeds["terminal"])
    results[-1]["exact_terminal_and_zero_others"] = bool(exact_time and all(
        np.all(value == 0) for name, value in zero_time.items() if name != "initial"))
    results[-1]["passed"] &= results[-1]["exact_terminal_and_zero_others"]
    immutable = immutable_arrays(list(array_trace_arrays(trace).values()) + list(expected.values()))
    invalid = invalid_checks(context, trace)
    unchanged = trace_fingerprint(trace) == before
    return dict(case=prefix, passed=all(r["passed"] for r in results + invalid) and unchanged and immutable["passed"],
                checks=results, invalid=invalid, immutable=immutable, trace_unchanged=unchanged)


def invalid_checks(context, trace):
    records = []
    n, length = trace.inputs.shape[1], len(trace.inputs)
    readonly_owned = trace.states.copy()
    readonly_owned.setflags(write=False)
    calls = {
        "terminal_shape": lambda: context.vjp.pullback(trace, terminal=np.zeros((n, 1, 4, 2))),
        "margin_shape": lambda: context.vjp.pullback(trace, margin=np.zeros((length, n, 3))),
        "channel_shape": lambda: context.vjp.pullback(trace, channels=np.zeros((length, n, 4, 1))),
        "terminal_nan": lambda: context.vjp.pullback(trace, terminal=np.full((n, 2, 4, 2), np.nan)),
        "margin_inf": lambda: context.vjp.pullback(trace, margin=np.full((length, n, 4), np.inf)),
        "mutable_trace": lambda: context.vjp.pullback(replace(trace, states=trace.states.copy())),
        "owned_readonly_trace": lambda: context.vjp.pullback(replace(trace, states=readonly_owned)),
        "wrong_signature": lambda: context.vjp.pullback(replace(trace, signature="invalid")),
        "wrong_type": lambda: context.vjp.pullback(SimpleNamespace(signature=trace.signature)),
        "stage_shape": lambda: context.vjp.pullback(replace(trace, stage_rhs=freeze(trace.stage_rhs[..., :1]))),
        "empty_batch": lambda: context.vjp.pullback(replace(trace, inputs=freeze(np.zeros((length, 0, 1))))),
    }
    for name, call in calls.items():
        _, error = attempt(call)
        records.append(dict(case=name, error=error, passed=error is not None and error["type"] == "ValueError"))
    forward, network, cell = context.candidate, context.candidate.network, context.vjp.cell
    changed_risk = list(network.risk_weights)
    changed_risk[0] = changed_risk[0] + 0.125
    mutations = [("cell_epsilon", cell, "epsilon", np.nextafter(cell.epsilon, np.inf)),
        ("cell_gamma", cell, "gamma", np.nextafter(cell.gamma, np.inf)),
        ("network_dt", network, "dt", np.nextafter(network.dt, np.inf)),
        ("network_substeps", network, "substeps", network.substeps + 1),
        ("network_risk", network, "risk_weights", tuple(changed_risk)),
        ("forward_signature", forward, "signature", "invalid"),
        ("forward_network", forward, "network", SimpleNamespace()),
        ("scalar_network", forward.scalar, "network", SimpleNamespace()),
        ("channel_cell", forward.channels, "cell", SimpleNamespace()),
        ("network_first_cell", network, "cells", ((SimpleNamespace(), *network.cells[0][1:]), network.cells[1]))]
    original_signature = network.signature()
    for name, owner, attribute, value in mutations:
        original = getattr(owner, attribute)
        # PhaseCell is a frozen dataclass. This isolated negative test bypasses
        # that guard deliberately, restores it in finally, and runs no forward.
        setter = object.__setattr__ if owner is cell else setattr
        try:
            setter(owner, attribute, value)
            _, error = attempt(lambda: context.vjp.pullback(trace))
        finally:
            setter(owner, attribute, original)
        restored = network.signature() == original_signature and forward.signature == original_signature
        records.append(dict(case=name, error=error, original_configuration_restored=restored,
                            controlled_frozen_dataclass_mutation=owner is cell,
                            passed=error is not None and error["type"] == "ValueError" and restored))
    return records


def structural_cases(context, store, report_progress=None):
    results = []
    for key, (weights, body) in context.models.items():
        value, error = attempt(lambda: one_model(context, store, key, weights, body))
        results.append(value if error is None else dict(case=list(key), passed=False, error=error))
        if report_progress:
            report_progress(dict(section="structural", completed_models=len(results)))
    return dict(passed=len(results) == 12 and all(r["passed"] for r in results), models=results)
