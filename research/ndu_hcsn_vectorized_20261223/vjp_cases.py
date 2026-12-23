"""All frozen kernel and full-chain comparisons, retaining failures in place."""
import numpy as np

from records import (array_trace_arrays, batch_arrays, compare_arrays, immutable_arrays,
                     scalar_trace_arrays)
from qualify_forward import synthetic_bodies, synthetic_initial
from vjp_records import (adjoint_arrays, bridge_arrays, compare, exact_zero_inputs,
                         make_seeds, scalar_rows, scalar_vjp, trace_fingerprint, work_check)


def attempt(call):
    try:
        return call(), None
    except Exception as error:
        return None, dict(type=type(error).__name__, message=str(error))


def kernel_case(context, store, case, scalar_call, array_call, length, n, batches=False):
    seeds = make_seeds(length, n)
    store.pair(case + "/seeds", seeds, {})
    reference, reference_error = attempt(scalar_call)
    candidate, candidate_error = attempt(array_call)
    convert_ref = (lambda b: batch_arrays(b, True)) if batches else scalar_trace_arrays
    convert_array = (lambda b: batch_arrays(b, False)) if batches else array_trace_arrays
    left = convert_ref(reference) if reference is not None else {}
    right = convert_array(candidate) if candidate is not None else {}
    if reference is not None:
        traces = reference.traces if batches else reference
        left.update({"body/" + k: v for k, v in traces[0].parameters.items()})
    if candidate is not None:
        trace = candidate.trace if batches else candidate
        right.update({"body/" + k: v for k, v in trace.parameters.items()})
    store.pair(case + "/forward", left, right)
    forward_check = compare_arrays(left, right, context.protocol["tolerances"])
    result = dict(case=case, forward=forward_check, errors={}, passed=False)
    for label, error in (("reference_forward", reference_error), ("candidate_forward", candidate_error)):
        if error:
            result["errors"][label] = error
    if reference is None or candidate is None:
        return result
    before = trace_fingerprint(trace)
    original, original_error = attempt(lambda: scalar_vjp(context, traces, seeds))
    same, same_error = attempt(lambda: scalar_vjp(context, scalar_rows(context, trace), seeds))
    actual, actual_error = attempt(lambda: context.vjp.pullback(trace, **seeds))
    actual_arrays = adjoint_arrays(actual) if actual is not None else {}
    comparisons = {}
    for label, pair, error in (("original_forward", original, original_error), ("same_trace", same, same_error)):
        expected_arrays = pair[0] if pair is not None else {}
        store.pair(case + "/adjoint/" + label, expected_arrays, actual_arrays)
        check = compare(expected_arrays, actual_arrays, context.vjp_protocol["tolerances"][label], aggregate=True)
        if pair is not None and actual is not None:
            check["work"] = work_check(pair[1], actual.work, length, n)
            check["passed"] &= check["work"]["passed"]
        if error:
            result["errors"][label] = error
        comparisons[label] = check
    if actual_error:
        result["errors"]["candidate_pullback"] = actual_error
    unchanged = trace_fingerprint(trace) == before
    immutable = immutable_arrays(list(right.values()) + list(actual_arrays.values()))
    exact_zero = actual is not None and exact_zero_inputs(actual_arrays)
    zero_time = length != 0 or (actual is not None and np.array_equal(actual.initial, seeds["terminal"])
        and all(np.all(value == 0) for value in actual.parameters.values()))
    result.update(comparisons=comparisons, trace_unchanged=unchanged, immutable=immutable,
                  zero_input_derivatives_exact=bool(exact_zero), zero_time_identity_exact=bool(zero_time))
    result["passed"] = (forward_check["passed"] and all(v["passed"] for v in comparisons.values())
        and not result["errors"] and unchanged and immutable["passed"] and exact_zero and zero_time)
    return result


def bridge_case(context, store, case, weights, body, steps, n=32):
    args = (weights, body, context.x[:n], context.target[:n], context.label[:n], steps)
    reference, reference_error = attempt(lambda: context.scalar.loss_and_grad(*args))
    candidate, candidate_error = attempt(lambda: context.vjp.loss_and_grad(*args))
    left = bridge_arrays(reference) if reference is not None else {}
    right = bridge_arrays(candidate) if candidate is not None else {}
    store.pair(case, left, right)
    result = compare(left, right, context.vjp_protocol["tolerances"]["bridge"])
    result.update(case=case, errors={})
    for name, error in (("reference", reference_error), ("candidate", candidate_error)):
        if error:
            result["errors"][name] = error
    if reference is not None and candidate is not None:
        a, b = reference[-1], candidate[-1]
        work = all(a[k][name] == b[k].get(name) for k in ("forward_work", "adjoint_work") for name in a[k])
        counts = all(a[name] == b[name] for name in ("trainable_encoder_head_parameters", "trainable_body_parameters"))
        immutable = immutable_arrays([*candidate[1].values(), *candidate[2].values(), candidate[3]])
        result.update(reference_metrics=a, candidate_metrics=b, logical_work_equal=work,
                      parameter_counts_equal=counts, immutable=immutable)
        result["passed"] &= work and counts and immutable["passed"]
    result["passed"] &= not result["errors"]
    return result


def kernel_and_bridge_cases(context, store, report_progress=None):
    real, synthetic, bridge = [], [], []
    for (seed, arm, epoch), (weights, body) in context.models.items():
        for steps in context.vjp_protocol["real_kernel"]["steps"]:
            case = f"real/{seed}/{arm}/epoch_{epoch}/steps_{steps}"
            real.append(kernel_case(context, store, case,
                lambda: context.scalar.forward(weights, body, context.x[:32], steps),
                lambda: context.candidate.forward(weights, body, context.x[:32], steps),
                steps, 32, batches=True))
            bridge.append(bridge_case(context, store, "bridge/" + case, weights, body, steps))
        if report_progress:
            report_progress(dict(section="real_and_bridge", completed_models=len(real) // 4))
    initial = synthetic_initial(context.scalar.network.cells[0][0])
    for name, body in synthetic_bodies(context).items():
        for steps in context.vjp_protocol["synthetic_kernel"]["steps"]:
            case = f"synthetic/{name}/steps_{steps}"
            synthetic.append(kernel_case(context, store, case,
                lambda: tuple(context.scalar.network.run(np.zeros((steps, 1)), body, tuple(row)) for row in initial),
                lambda: context.candidate.run(np.zeros((steps, 8, 1)), body, initial), steps, 8))
        if report_progress:
            report_progress(dict(section="synthetic", completed_bodies=len(synthetic) // 4))
    passed = (len(real) == 48 and len(synthetic) == 16 and len(bridge) == 48
              and all(item["passed"] for item in real + synthetic + bridge))
    return dict(passed=bool(passed), real=real, synthetic=synthetic, bridge=bridge)
