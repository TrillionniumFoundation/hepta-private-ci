"""Graph semantics and storage/layout checks on the predeclared four rows."""
import numpy as np
from qualification_candidate import (evaluate, gradient_arrays, make,
                                     module_values, tensor_array)
from qualification_records import (Capture, arrays_identity, compare,
                                   exception_record)
from qualification_reference import (BODY_NAMES, actual_inputs, body_arrays,
    cotangent, scalar_forward, scalar_value_and_grad, storage)

MODEL = (1103, "phase_trainable", 4)


def seeded_row(context, hidden, body, dtype, arrays):
    seed = np.zeros((4, 16), dtype=dtype)
    seed[1] = cotangent(4)[1]
    arrays["cotangent"] = seed
    reference, candidate = Capture(arrays, "reference"), Capture(arrays, "candidate")
    scalar_value_and_grad(context, hidden, body, 4, seed, dtype, capture=reference)
    _, metadata = evaluate(context, hidden, body, dtype, 4, seed, capture=candidate)
    comparison = compare(reference, candidate, dtype)
    isolated = bool(np.all(candidate["hidden_grad"][[0, 2, 3]] == 0))
    return dict(passed=comparison["passed"] and isolated,
                exact_unseeded_hidden_zero=isolated, comparison=comparison,
                candidate=metadata, seeded_row=1)


def linearity(context, hidden, body, dtype, arrays):
    torch = context.torch
    module, h = make(context, hidden, body, dtype, 4)
    before = dict(hidden=tensor_array(h), **module_values(module))
    y = module(h)
    arrays["latent"] = tensor_array(y)
    parameters = tuple(getattr(module, name) for name in BODY_NAMES)
    first, second = storage(cotangent(4), dtype), storage(cotangent(4, 7), dtype)
    arrays.update(cotangent_first=first, cotangent_second=second,
                  cotangent_sum=first+second)
    observations = []
    for index, seed in enumerate((first, second, first+second)):
        values = torch.autograd.grad(y, (h, *parameters),
            torch.tensor(seed, dtype=getattr(torch, dtype)),
            retain_graph=index < 2, allow_unused=False)
        observed = gradient_arrays(values[0], values[1:])
        arrays.update({"gradient_%d_" % index+name: value for name, value in observed.items()})
        observations.append(observed)
    expected = {name: observations[0][name]+observations[1][name]
                for name in observations[0]}
    comparison = compare(expected, observations[2], dtype)
    unchanged = arrays_identity(before) == arrays_identity(
        dict(hidden=tensor_array(h), **module_values(module)))
    return dict(passed=comparison["passed"] and unchanged, comparison=comparison,
                same_retained_graph=True, tensors_unchanged=unchanged,
                second_cotangent_offset=7)


def frozen_body(context, hidden, body, dtype, arrays):
    torch = context.torch
    module, h = make(context, hidden, body, dtype, 4, train_body=False)
    before = module_values(module)
    seed = storage(cotangent(4), dtype)
    arrays["cotangent"] = seed
    y = module(h)
    arrays["candidate_latent"] = tensor_array(y)
    y.backward(torch.tensor(seed, dtype=getattr(torch, dtype)))
    actual = dict(latent=tensor_array(y), hidden_grad=tensor_array(h.grad))
    arrays.update({"candidate_"+name: value for name, value in actual.items()})
    reference, _, _ = scalar_value_and_grad(context, hidden, body, 4, seed, dtype)
    arrays.update({"reference_"+name: value for name, value in reference.items()})
    comparison = compare({name: reference[name] for name in actual}, actual, dtype)
    absent = all(getattr(module, name).grad is None and
                 not getattr(module, name).requires_grad for name in BODY_NAMES)
    nonzero = bool(np.any(actual["hidden_grad"] != 0))
    unchanged = arrays_identity(before) == arrays_identity(module_values(module))
    return dict(passed=comparison["passed"] and absent and nonzero and unchanged,
                comparison=comparison, all_body_gradients_none=absent,
                hidden_gradient_nonzero=nonzero, body_unchanged=unchanged)


def version_check(context, hidden, body, dtype, arrays, field):
    torch = context.torch
    module, h = make(context, hidden, body, dtype, 4)
    y = module(h)
    arrays["latent_before_mutation"] = tensor_array(y)
    tensor = h if field == "hidden" else getattr(module, field)
    arrays["saved_before"] = tensor_array(tensor)
    before = tensor._version
    # Even a byte-preserving in-place write must advance Torch's version.
    with torch.no_grad():
        tensor.add_(0)
    arrays["saved_after"] = tensor_array(tensor)
    after = tensor._version
    rejected, error = False, None
    try:
        y.backward(torch.tensor(cotangent(4), dtype=getattr(torch, dtype)))
    except RuntimeError as caught:
        error = exception_record(caught)
        rejected = "inplace" in str(caught).lower() or "version" in str(caught).lower()
    return dict(passed=rejected and after > before, mutated_tensor=field,
                mutation="add_(0): byte-preserving write with a changed version",
                before_version=before, after_version=after,
                saved_tensor_version_rejected=rejected, error=error)


def second_order(context, hidden, body, dtype, arrays):
    torch = context.torch
    module, h = make(context, hidden, body, dtype, 4)
    y = module(h)
    first = torch.autograd.grad(y, h,
        torch.tensor(cotangent(4), dtype=getattr(torch, dtype)),
        create_graph=True, allow_unused=False)[0]
    arrays["latent"] = tensor_array(y)
    arrays["first_hidden_gradient"] = tensor_array(first)
    rejected, error = False, None
    try:
        second = torch.autograd.grad(first.sum(), h, allow_unused=False)[0]
        arrays["unexpected_second_derivative"] = tensor_array(second)
    except RuntimeError as caught:
        rejected, error = True, exception_record(caught)
    finite = bool(np.isfinite(arrays["first_hidden_gradient"]).all())
    return dict(passed=rejected and finite, first_order_completed=True,
                first_order_finite=finite, second_derivative_rejected=rejected,
                first_gradient_requires_grad=first.requires_grad, error=error)


def projection(context, hidden, body, dtype, arrays):
    torch = context.torch
    module, h = make(context, hidden, body, dtype, 4)
    with torch.no_grad():
        module.bias_0.fill_(4.5)
        module.U_1.fill_(1.25)
        module.bias_1.fill_(-4.5)
    illegal = module_values(module)
    arrays.update({"before_projection_"+name: value for name, value in illegal.items()})
    rejected, error = False, None
    try:
        unexpected = module(h)
        arrays["unexpected_unprojected_output"] = tensor_array(unexpected)
    except ValueError as caught:
        rejected, error = True, exception_record(caught)
    no_clipping = arrays_identity(illegal) == arrays_identity(module_values(module))
    same_object = module.project_body_() is module
    after = module_values(module)
    arrays.update({"after_projection_"+name: value for name, value in after.items()})
    expected = {name: np.clip(value, -1 if name == "U_1" else -4,
                             1 if name == "U_1" else 4)
                for name, value in illegal.items()}
    exact_projection = arrays_identity(after) == arrays_identity(expected)
    projected_body = module.body_snapshot()
    latent, _ = scalar_forward(context, hidden, projected_body, 4)
    candidate = tensor_array(module(h))
    arrays.update(reference_latent=storage(latent, dtype), candidate_latent=candidate)
    comparison = compare({"latent": storage(latent, dtype)}, {"latent": candidate}, dtype)
    return dict(passed=rejected and no_clipping and same_object and exact_projection
                       and comparison["passed"],
                illegal_forward_rejected=rejected, forward_did_not_clip=no_clipping,
                explicit_projection_exact=exact_projection, returns_same_module=same_object,
                comparison=comparison, rejection=error)


def noncontiguous(context, hidden, body, dtype, arrays):
    seed = storage(cotangent(4), dtype)
    arrays["cotangent"] = seed
    contiguous, first = evaluate(context, hidden, body, dtype, 4, seed,
                                capture=Capture(arrays, "contiguous"))
    strided, second = evaluate(context, hidden, body, dtype, 4, seed,
                               noncontiguous=True, capture=Capture(arrays, "strided"))
    comparison = compare(contiguous, strided, dtype)
    return dict(passed=comparison["passed"] and not second["hidden_contiguous"],
                comparison=comparison, contiguous=first, noncontiguous=second,
                byte_equal=arrays_identity(contiguous) == arrays_identity(strided))


def run(context, evidence):
    results = []
    for dtype in ("float64", "float32"):
        z, hidden, body = actual_inputs(context, MODEL, 4, dtype)
        checks = [("row_isolation", seeded_row), ("linearity", linearity),
                  ("frozen_body", frozen_body)]
        checks += [("saved_version_"+field,
                    lambda c, h, b, d, a, field=field: version_check(c, h, b, d, a, field))
                   for field in ("hidden", *BODY_NAMES)]
        checks += [("second_order_unsupported", second_order),
                   ("explicit_projection", projection), ("noncontiguous", noncontiguous)]
        for label, operation in checks:
            name = "structure_"+dtype+"_"+label
            arrays = dict(x=context.x[:4], original_id=context.ids[:4],
                          preactivation=z, hidden=hidden,
                          cotangent=storage(cotangent(4), dtype), **body_arrays(body))
            item = dict(case=name, dtype=dtype, model=list(MODEL), passed=False)
            try:
                item.update(operation(context, hidden, body, dtype, arrays))
            except Exception as error:
                item["error"] = exception_record(error)
            evidence.add(name, arrays, item)
            results.append(item)
    return dict(passed=len(results) == 20 and all(item["passed"] for item in results),
                expected_cases=20, cases=len(results), results=results)
