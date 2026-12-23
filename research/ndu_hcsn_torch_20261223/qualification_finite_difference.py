"""336 fixed coordinate stencils against the original scalar forward objective."""
import numpy as np
from qualification_candidate import module_values, tensor_array
from qualification_context import MODEL_KEYS
from qualification_records import arrays_identity, exception_record
from qualification_reference import (BODY_NAMES, body_arrays, branch_equal,
    branch_observables, cotangent, preactivation, scalar_forward, stored_body)

STEPS = (2e-5, 1e-5)


def coordinates():
    result = [("preactivation", i) for i in range(32)]
    for name, count in (("bias_0", 4), ("U_1", 16), ("bias_1", 4)):
        result += [(name, i) for i in range(count)]
    return result


def baseline(context, model, arrays):
    torch = context.torch
    z = np.array(preactivation(context, model, 2), np.float64, copy=True)
    body = stored_body(context.models[model][1], "float64")
    seed = cotangent(2)
    arrays.update(preactivation=z, hidden=np.tanh(z), cotangent=seed,
                  x=context.x[:2], original_id=context.ids[:2], **body_arrays(body))
    latent, traces = scalar_forward(context, np.tanh(z), body, 4)
    branches = branch_observables(context, traces)
    arrays.update({"reference_"+name: value for name, value in branches.items()})
    arrays["reference_latent"] = latent
    arrays["reference_objective"] = np.asarray(np.sum(latent*seed), np.float64)
    module = context.phase.PhaseInitial(context.candidate, body, steps=4,
                                        dtype=torch.float64, train_body=True)
    zt = torch.tensor(z, dtype=torch.float64, requires_grad=True)
    before = dict(preactivation=tensor_array(zt), **module_values(module))
    ht = torch.tanh(zt)
    yt = module(ht)
    arrays["candidate_hidden"] = tensor_array(ht)
    arrays["candidate_latent"] = tensor_array(yt)
    parameters = tuple(getattr(module, name) for name in BODY_NAMES)
    bars = torch.autograd.grad(yt, (zt, *parameters),
                              torch.tensor(seed, dtype=torch.float64),
                              allow_unused=False, create_graph=False)
    derivatives = {"preactivation": tensor_array(bars[0])}
    derivatives.update({name: tensor_array(value) for name, value in zip(BODY_NAMES, bars[1:])})
    arrays.update({name+"_grad": value for name, value in derivatives.items()})
    after = dict(preactivation=tensor_array(zt), **module_values(module))
    if arrays_identity(before) != arrays_identity(after):
        raise AssertionError("Finite-difference baseline mutated Torch tensors")
    if any(not np.isfinite(value).all() for value in derivatives.values()):
        raise ArithmeticError("Nonfinite chained Torch derivative")
    return z, body, seed, branches, derivatives


def stencil(context, z, body, seed, name, coordinate, delta, arrays):
    perturbed_z = z.copy()
    perturbed_body = {key: value.copy() for key, value in body.items()}
    target = perturbed_z if name == "preactivation" else perturbed_body[name]
    target.flat[coordinate] += delta
    hidden = np.tanh(perturbed_z)
    arrays.update(preactivation=perturbed_z, hidden=hidden, cotangent=seed,
                  delta=np.asarray(delta), **body_arrays(perturbed_body))
    context.scalar.check_body(perturbed_body)
    latent, traces = scalar_forward(context, hidden, perturbed_body, 4)
    branches = branch_observables(context, traces)
    objective = float(np.sum(latent*seed, dtype=np.float64))
    if not np.isfinite(objective):
        raise ArithmeticError("Nonfinite original scalar finite-difference objective")
    arrays.update(latent=latent, objective=np.asarray(objective), **branches)
    return objective, branches, arrays


def scaled_error(numerical, analytic):
    return abs(numerical-analytic)/(1+abs(numerical)+abs(analytic))


def run(context, evidence):
    results, baselines = [], []
    stencil_count = 0
    for model in MODEL_KEYS:
        prefix = "fd_%d_%s_e4" % (model[0], model[1])
        baseline_arrays = {}
        base = None
        info = dict(model=list(model), passed=False)
        try:
            base = baseline(context, model, baseline_arrays)
            info["passed"] = True
        except Exception as error:
            info["error"] = exception_record(error)
        evidence.add(prefix+"_baseline", baseline_arrays, info)
        baselines.append(info)
        for direction, (field, coordinate) in enumerate(coordinates()):
            name = prefix+"_coordinate_%02d" % direction
            arrays = {}
            item = dict(case=name, model=list(model), field=field,
                        flat_coordinate=coordinate, steps=list(STEPS),
                        passed=False, stencil_results=[])
            if base is None:
                item["error"] = dict(type="UnavailableBaseline",
                                     message="Retained failed baseline prevents this stencil")
                evidence.add(name, arrays, item)
                results.append(item)
                continue
            z, body, seed, branches, derivatives = base
            analytic = float(derivatives[field].flat[coordinate])
            arrays["torch_coordinate_derivative"] = np.asarray(analytic)
            values = []
            for scale_index, h in enumerate(STEPS):
                for sign in (1, -1):
                    label = "h%d_%s" % (scale_index, "plus" if sign == 1 else "minus")
                    detail = dict(label=label, delta=sign*h, passed=False)
                    observed = {}
                    try:
                        objective, shifted, observed = stencil(
                            context, z, body, seed, field, coordinate, sign*h, observed)
                        arrays.update({label+"_"+key: value for key, value in observed.items()})
                        stable = branch_equal(branches, shifted)
                        detail.update(objective=objective, branch_preserved=stable,
                                      legal_body=True, passed=stable)
                        values.append(objective)
                        stencil_count += 1
                    except Exception as error:
                        detail["error"] = exception_record(error)
                        values.append(None)
                    arrays.update({label+"_"+key: value for key, value in observed.items()})
                    item["stencil_results"].append(detail)
            if all(value is not None for value in values):
                d0 = (values[0]-values[1])/(2*STEPS[0])
                d1 = (values[2]-values[3])/(2*STEPS[1])
                richardson = (4*d1-d0)/3
                errors = [scaled_error(value, analytic) for value in (d0, d1, richardson)]
                arrays.update(centered_differences=np.asarray((d0, d1)),
                              richardson=np.asarray(richardson),
                              scaled_errors=np.asarray(errors),
                              stencil_objectives=np.asarray(values))
                numeric_ok = (all(np.isfinite(errors)) and
                              errors[0] <= 2e-6 and errors[1] <= 2e-6 and errors[2] <= 5e-7)
                item.update(centered=[d0, d1], richardson=richardson,
                            analytic=analytic, scaled_errors=errors,
                            centered_limit=2e-6, richardson_limit=5e-7,
                            passed=numeric_ok and all(value["passed"] for value in item["stencil_results"]))
            evidence.add(name, arrays, item)
            results.append(item)
    return dict(passed=(len(results) == 336 and stencil_count == 1344
                        and all(item["passed"] for item in baselines+results)),
                expected_models=6, expected_directions=336, directions=len(results),
                expected_stencils=1344, completed_stencils=stencil_count,
                baselines=baselines, results=results)
