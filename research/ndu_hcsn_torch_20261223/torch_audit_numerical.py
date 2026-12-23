"""Recompute all retained numeric comparisons and coordinate-stencil arithmetic."""
import math
import struct

from torch_audit_bindings import ACTIVE, BODY, MODELS, check_base
from torch_audit_io import (array, branch_check, close_number, compare, compare_record, dyadic,
                            exact, objective_check, prefixed, require, scalar)

FIELDS = ("latent", "hidden_grad", "bias_0_grad", "U_1_grad", "bias_1_grad")
STEPS = (2e-5, 1e-5)


def attempted(name, operation):
    try:
        return dict(case=name, **operation())
    except Exception as error:
        return dict(case=name, passed=False, audit_error_type=type(error).__name__, audit_error=str(error))


def check_gradients(values, n, dtype, prefix):
    storage = "<f8" if dtype == "float64" else "<f4"
    shapes = dict(latent=(n, 16), hidden_grad=(n, 16),
                  bias_0_grad=(4,), U_1_grad=(4, 4), bias_1_grad=(4,))
    for name, shape in shapes.items():
        value = values[prefix+name]
        require(value.dtype == storage and value.shape == shape and value.finite,
                "Finite represented output/gradient layout: "+prefix+name)


def numeric_case(context, retained, item):
    model, dtype, n, steps = tuple(item["model"]), item["dtype"], item["batch"], item["steps"]
    values, recorded = retained.case(item["case"])
    require(recorded == item, "Numerical section/index details differ")
    check_base(context, values, model, n, dtype)
    storage = "<f8" if dtype == "float64" else "<f4"
    exact(values["cotangent"], dyadic((n, 16), dtype=storage), "Fixed numerical cotangent")
    for role in ("reference_", "candidate_"):
        check_gradients(values, n, dtype, role)
    observed = compare(prefixed(values, "reference_", FIELDS), prefixed(values, "candidate_", FIELDS), dtype)
    compare_record(observed, item["comparison"])
    for name, shape in (("reference_external_input_grad", (n, steps, 1)),
                        ("reference_inactive_U0_grad", (n, 4, 1))):
        require(values[name].shape == shape and values[name].dtype == "<f8"
                and all(v == 0 for v in values[name].values), "Exact inactive reference cotangent")
    zero = None
    if steps == 0:
        zero = all(v == 0 for role in ("reference_", "candidate_") for name in ACTIVE
                   for v in values[role+name+"_grad"].values)
        require(zero and item["zero_body_at_time_zero"] is True, "Zero-time body derivative")
    else:
        require(item["zero_body_at_time_zero"] is None, "Zero-time predicate outside zero time")
    return dict(passed=observed["passed"] and item["passed"], comparison=observed,
                zero_time_body=zero, input_identity_bound=True)


def numerical(context, retained, section):
    require(len(section["results"]) == 96 and section["expected_cases"] == section["cases"] == 96,
            "Numerical case coverage")
    lookup = {row["case"]: row for row in section["results"]}
    expected = {}
    for model in MODELS:
        for dtype in ("float64", "float32"):
            for n in (1, 8):
                for steps in (0, 1, 4, 8):
                    name = "numeric_%d_%s_e4_%s_n%d_t%d" % (model[0], model[1], dtype, n, steps)
                    expected[name] = (model, dtype, n, steps)
    require(set(lookup) == set(expected), "Exact numerical case names")
    results = []
    for name, (model, dtype, n, steps) in expected.items():
        item = lookup[name]
        require((tuple(item["model"]), item["dtype"], item["batch"], item["steps"])
                == (model, dtype, n, steps), "Numerical case coordinates")
        results.append(attempted(name, lambda item=item: numeric_case(context, retained, item)))
    return results


def coordinates():
    return [("preactivation", i) for i in range(32)] + [
        (name, i) for name, size in (("bias_0", 4), ("U_1", 16), ("bias_1", 4)) for i in range(size)]


def baseline(context, retained, model, info):
    name = "fd_%d_%s_e4_baseline" % (model[0], model[1])
    values, recorded = retained.case(name)
    require(recorded == info and tuple(info["model"]) == model and info["passed"] is True,
            "Complete FD baseline receipt")
    check_base(context, values, model, 2, "float64")
    exact(values["cotangent"], dyadic((2, 16)), "Fixed FD cotangent")
    objective = objective_check(values["reference_latent"], values["cotangent"],
                                scalar(values["reference_objective"]))
    masks = {name: values["reference_"+name]
             for name in ("endpoint_x", "stage_x", "endpoint_branch", "stage_branch")}
    require(masks["endpoint_x"].shape == (2, 5, 2, 4)
            and masks["stage_x"].shape == (2, 4, 2, 2, 4, 4), "FD baseline branch axes")
    branch_check(masks, masks)
    for field, shape in (("preactivation", (2, 16)), *((n, BODY[n]) for n in ACTIVE)):
        value = values[field+"_grad"]
        require(value.dtype == "<f8" and value.shape == shape and value.finite, "Baseline F64 analytic gradient")
    require(values["candidate_hidden"].shape == (2, 16) and values["candidate_hidden"].dtype == "<f8"
            and values["candidate_latent"].shape == (2, 16) and values["candidate_latent"].dtype == "<f8"
            and values["candidate_hidden"].finite and values["candidate_latent"].finite,
            "Retained candidate baseline observable axes")
    hidden_comparison = compare({"hidden": values["hidden"]},
                                {"hidden": values["candidate_hidden"]}, "float64")
    require(hidden_comparison["passed"], "Candidate baseline retained tanh relation")
    objective["candidate_hidden_comparison"] = hidden_comparison
    return values, masks, objective


def exact_float(actual, wanted, label):
    require(math.isfinite(actual) and math.isfinite(wanted)
            and struct.pack("<d", actual) == struct.pack("<d", wanted), label)


def finite_difference_case(retained, baseline_values, masks, model, field, coordinate, item):
    values, recorded = retained.case(item["case"])
    require(recorded == item and tuple(item["model"]) == model and item["field"] == field
            and item["flat_coordinate"] == coordinate and item["steps"] == list(STEPS),
            "Fixed FD coordinate identity")
    analytic = baseline_values[field+"_grad"].values[coordinate]
    exact_float(scalar(values["torch_coordinate_derivative"]), analytic, "Saved analytic coordinate")
    require(len(item["stencil_results"]) == 4, "All four FD stencils")
    observations, originals = [], []
    keys = ("preactivation", "body_U_0", "body_bias_0", "body_U_1", "body_bias_1")
    for j, h in enumerate(STEPS):
        for sign, suffix in ((1, "plus"), (-1, "minus")):
            prefix = f"h{j}_{suffix}_"
            report = item["stencil_results"][2*j+(sign == -1)]
            require(report["label"] == f"h{j}_{suffix}" and report["delta"] == sign*h
                    and report.get("legal_body") is True and report.get("branch_preserved") is True
                    and report.get("passed") is True, "Recorded legal unchanged stencil")
            delta = scalar(values[prefix+"delta"])
            exact_float(delta, sign*h, "Prescribed binary64 perturbation")
            for key in keys:
                original = baseline_values[key]
                target = "preactivation" if field == "preactivation" else "body_"+field
                expected = original
                if key == target:
                    changed = list(original.values); changed[coordinate] += delta
                    expected = array(original.dtype, original.shape, changed)
                exact(values[prefix+key], expected, "Exact one-coordinate perturbation: "+key)
            for name in BODY:
                body = values[prefix+"body_"+name]
                bound = 0 if name == "U_0" else 1 if name == "U_1" else 4
                require(body.shape == BODY[name] and body.finite and all(abs(v) <= bound for v in body.values),
                        "Perturbed legal body domain")
            z, hidden = values[prefix+"preactivation"], values[prefix+"hidden"]
            wanted_hidden = array("<f8", z.shape, (math.tanh(v) for v in z.values))
            require(compare({"hidden": wanted_hidden}, {"hidden": hidden}, "float64")["passed"],
                    "Perturbed retained tanh relation")
            exact(values[prefix+"cotangent"], baseline_values["cotangent"], "FD cotangent unchanged")
            branch_check(values, masks, prefix)
            observed = scalar(values[prefix+"objective"])
            exact_float(observed, report["objective"], "Saved stencil objective scalar")
            calculation = objective_check(values[prefix+"latent"], values[prefix+"cotangent"], observed)
            originals.append(observed); observations.append(calculation)
    d0 = (originals[0]-originals[1])/(2*STEPS[0])
    d1 = (originals[2]-originals[3])/(2*STEPS[1])
    richardson = (4*d1-d0)/3
    errors = [abs(value-analytic)/(1+abs(value)+abs(analytic)) for value in (d0, d1, richardson)]
    expected = {"centered_differences": array("<f8", (2,), (d0, d1)),
                "richardson": array("<f8", (), (richardson,)),
                "scaled_errors": array("<f8", (3,), errors),
                "stencil_objectives": array("<f8", (4,), originals)}
    for name, wanted in expected.items():
        exact(values[name], wanted, "Exact original-scalar stencil arithmetic: "+name)
    require(len(item["centered"]) == 2 and len(item["scaled_errors"]) == 3,
            "Complete recorded difference/error vectors")
    for value, wanted in zip(item["centered"], (d0, d1)):
        exact_float(value, wanted, "Reported centered difference")
    exact_float(item["richardson"], richardson, "Reported Richardson")
    exact_float(item["analytic"], analytic, "Reported analytic derivative")
    require(item["centered_limit"] == 2e-6 and item["richardson_limit"] == 5e-7,
            "Frozen derivative thresholds")
    for value, wanted in zip(item["scaled_errors"], errors):
        exact_float(value, wanted, "Reported scaled error")
    passed = errors[0] <= 2e-6 and errors[1] <= 2e-6 and errors[2] <= 5e-7
    require(item["passed"] == passed, "Recorded finite-difference verdict")
    return dict(passed=passed, independent_objectives=observations, centered=[d0, d1],
                richardson=richardson, analytic=analytic, scaled_errors=errors)


def finite_differences(context, retained, section):
    require(section["expected_models"] == 6 and section["expected_directions"] == section["directions"] == 336
            and section["expected_stencils"] == section["completed_stencils"] == 1344,
            "Complete finite-difference coverage")
    require(len(section["baselines"]) == 6 and len(section["results"]) == 336, "FD record counts")
    bases = {tuple(item["model"]): item for item in section["baselines"]}
    lookup = {item["case"]: item for item in section["results"]}
    expected = {"fd_%d_%s_e4_coordinate_%02d" % (model[0], model[1], j)
                for model in MODELS for j in range(56)}
    require(set(bases) == set(MODELS) and set(lookup) == expected, "Exact FD names/models")
    reports, baseline_reports = [], []
    for model in MODELS:
        prefix = "fd_%d_%s_e4" % (model[0], model[1])
        try:
            values, masks, objective = baseline(context, retained, model, bases[model])
            baseline_reports.append(dict(case=prefix+"_baseline", passed=True, objective=objective))
        except Exception as error:
            baseline_reports.append(dict(case=prefix+"_baseline", passed=False,
                audit_error_type=type(error).__name__, audit_error=str(error)))
            values, masks = None, None
        for j, (field, coordinate) in enumerate(coordinates()):
            name = prefix+"_coordinate_%02d" % j
            if values is None:
                retained.case(name)
                reports.append(dict(case=name, passed=False, audit_error="Failed FD baseline"))
            else:
                reports.append(attempted(name, lambda name=name, field=field, coordinate=coordinate:
                    finite_difference_case(retained, values, masks, model, field, coordinate, lookup[name])))
    return baseline_reports, reports
