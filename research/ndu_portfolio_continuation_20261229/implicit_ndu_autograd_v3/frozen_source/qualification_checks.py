"""Compare actual forward/backward calls to independently solved objectives."""
from dataclasses import asdict
from decimal import Decimal, localcontext
import math
import torch
from implicit_ndu import Profile, Trace, ndu_backup
import decimal_reference as reference
from qualification_cases import BASE, CASES, SHARED_THETA, GATES


def tensor(values, gradients=False):
    return torch.tensor(values, dtype=torch.float64, requires_grad=gradients)


def json_number(value):
    return value if math.isfinite(value) else str(value)


def compare(actual, expected, absolute, relative, records):
    with localcontext() as context:
        context.prec = reference.PRECISION
        for index, (value, target) in enumerate(zip(actual, expected)):
            row = dict(index=index, actual=json_number(value), reference=str(target), passed=False)
            records.append(row)
            if not math.isfinite(value) or not target.is_finite():
                row["failure"] = "nonfinite compared derivative or value"
                continue
            error = abs(Decimal.from_float(value) - target)
            allowed = Decimal.from_float(absolute) + Decimal.from_float(relative) * abs(target)
            row.update(absolute_error=str(error), allowed=str(allowed), passed=error <= allowed)
        if len(actual) != len(expected):
            records.append(dict(kind="length_mismatch", actual_count=len(actual),
                                reference_count=len(expected), passed=False))
        if not all(row["passed"] for row in records):
            raise AssertionError("independent full-objective comparison failed")


def single_case(case, trace, ref_trace, row):
    profile = Profile(**case["profile"])
    y, logits, rate = [tensor(case[k], True) for k in ("y", "logits", "rate")]
    value = ndu_backup(y, logits, rate, profile, trace)
    row["actual_value"] = json_number(float(value.detach()))
    gradients = torch.autograd.grad(value, (y, logits, rate))
    actual = gradients[0].tolist() + gradients[1].tolist() + [float(gradients[2])]
    row["actual_derivatives"] = list(map(json_number, actual))
    size = y.numel()
    reference_value = reference.backup(case["y"], case["logits"], case["rate"], asdict(profile), ref_trace)
    row["reference_value"] = str(reference_value)
    vector = case["y"] + case["logits"] + [case["rate"]]
    expected = reference.finite_difference(
        lambda v: reference.backup(v[:size], v[size:2*size], v[-1], asdict(profile), ref_trace), vector)
    row["reference_derivatives"] = list(map(str, expected))
    row["value"], row["derivatives"] = [], []
    compare([float(value.detach())], [reference_value], GATES["value_absolute"], 0.0, row["value"])
    compare(actual, expected, GATES["derivative_absolute"], GATES["derivative_relative"], row["derivatives"])
    mass, minimum, logit_sum = (float(gradients[0].sum()), float(gradients[0].min()),
                                float(gradients[1].sum()))
    maximum_mass = 1/(1+profile.delta*(profile.rho-profile.lam))+2e-13
    valid = minimum >= -2e-13 and mass <= maximum_mass and abs(logit_sum) <= GATES["logit_sum_absolute"]
    row.update(continuation_mass=json_number(mass), continuation_minimum=json_number(minimum),
               maximum_mass=maximum_mass, logit_gradient_sum=json_number(logit_sum),
               monotonicity_mass_and_tangent_passed=valid, gradcheck=None)
    if not valid:
        raise AssertionError("monotonicity, mass or probability tangent diagnostic")
    if case["gradcheck"]:
        row["gradcheck_stage"] = "running"
        row["gradcheck"] = torch.autograd.gradcheck(
            lambda a,b,c: ndu_backup(a,b,c,profile,trace), (y,logits,rate),
            eps=GATES["gradcheck_eps"], atol=GATES["gradcheck_atol"],
            rtol=GATES["gradcheck_rtol"], raise_exception=True, fast_mode=False)
        if row["gradcheck"] is not True:
            raise AssertionError("torch gradcheck failed")
        row["gradcheck_stage"] = "complete"
    row["status"] = "complete"


def shared_objective(theta, profile, trace):
    last = ndu_backup(torch.stack((-0.7+0.1*theta[0], -1.1+0.15*theta[1], -0.2-0.05*theta[2])),
        torch.stack((theta[0], -theta[1], 0.2*theta[2])), -0.01+0.002*theta[2], profile, trace)
    middle = ndu_backup(torch.stack((last, -0.6+0.08*theta[0])),
        torch.stack((0.1*theta[1], -0.2*theta[2])), -0.008+0.001*theta[1], profile, trace)
    return ndu_backup(torch.stack((middle, -0.4+0.05*theta[2])),
        torch.stack((-0.3*theta[0], 0.25*theta[1])), -0.006+0.001*theta[0], profile, trace)


def shared_case(trace, ref_trace, row):
    profile = Profile(**BASE)
    theta = tensor(SHARED_THETA, True)
    value = shared_objective(theta, profile, trace)
    row["actual_value"] = json_number(float(value.detach()))
    gradient = torch.autograd.grad(value, theta)[0]
    row["actual_derivatives"] = list(map(json_number, gradient.tolist()))
    target = reference.shared_parameter_objective(SHARED_THETA, BASE, ref_trace)
    row["reference_value"] = str(target)
    expected = reference.finite_difference(
        lambda t: reference.shared_parameter_objective(t, BASE, ref_trace), SHARED_THETA)
    row["reference_derivatives"] = list(map(str, expected))
    row["value"], row["derivatives"] = [], []
    compare([float(value.detach())], [target], GATES["value_absolute"], 0.0, row["value"])
    compare(gradient.tolist(), expected, GATES["derivative_absolute"],
            GATES["derivative_relative"], row["derivatives"])
    row["gradcheck_stage"] = "running"
    row["gradcheck"] = torch.autograd.gradcheck(lambda t:shared_objective(t, profile, trace),
        (theta,), eps=GATES["gradcheck_eps"], atol=GATES["gradcheck_atol"],
        rtol=GATES["gradcheck_rtol"], raise_exception=True, fast_mode=False)
    if row["gradcheck"] is not True:
        raise AssertionError("shared parameter gradcheck")
    row.update(status="complete", gradcheck_stage="complete",
               continuation_probability_rate_paths_all_present=True)


def dependence_cases(trace, row):
    profile = Profile(**BASE)
    theta = tensor([0.2, -0.1], True)
    y, rate = tensor([-0.25, -1.5], True), tensor(-0.01, True)
    full = ndu_backup(y, theta, rate, profile, trace)
    gradient = torch.autograd.grad(full, theta)[0]
    row["full_probability_gradient"] = list(map(json_number, gradient.tolist()))
    fixed = ndu_backup(y, theta.detach(), rate, profile, trace)
    omitted = torch.autograd.grad(fixed, theta, allow_unused=True)[0]
    row["detached_probability_gradient"] = None if omitted is None else list(map(json_number, omitted.tolist()))
    row["probability_gradient_maximum"] = json_number(float(gradient.abs().max()))
    row["probability_omission_passed"] = omitted is None and float(gradient.abs().max()) > GATES["probability_omission_minimum"]
    if not row["probability_omission_passed"]:
        raise AssertionError("missing probability derivative counterexample")
    content = tensor([0.4], True)
    constant_graph = ndu_backup(y, tensor([0.1, 0.2]), rate, profile, trace)
    disconnected = torch.autograd.grad(constant_graph, content, allow_unused=True)[0]
    row["disconnected_content_gradient"] = None if disconnected is None else list(map(json_number, disconnected.tolist()))
    row["content_disconnected_passed"] = disconnected is None
    if not row["content_disconnected_passed"]:
        raise AssertionError("content-independent graph has no content gradient")
    row.update(status="complete", none_means_unconnected_not_missing_measurement=True)


def negative_cases(trace, records):
    profile = Profile(**BASE)

    def reject(name, operation, expected_type):
        before = len(trace.records)
        row = dict(name=name, expected_error_type=expected_type.__name__,
                   status="running", rejected=False)
        records.append(row)
        try:
            operation()
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error)[:240],
                       rejected=isinstance(error, expected_type), status="exception")
            if not row["rejected"]:
                raise
        else:
            row["status"] = "unexpected_acceptance"
            raise AssertionError("required rejection absent: "+name)
        finally:
            row["trace_records_added"] = len(trace.records)-before
        row["status"] = "complete"

    reject("float32", lambda:ndu_backup(torch.tensor([-0.2,-1.1],dtype=torch.float32),
        tensor([0.1,0.2]),tensor(-0.01),profile,trace), ValueError)
    reject("positive_continuation", lambda:ndu_backup(tensor([0.01,-1.1]),
        tensor([0.1,0.2]),tensor(-0.01),profile,trace), ValueError)
    reject("nonfinite_logits", lambda:ndu_backup(tensor([-0.2,-1.1]),
        tensor([float("inf"),0.2]),tensor(-0.01),profile,trace), ValueError)
    reject("positive_rate", lambda:ndu_backup(tensor([-0.2,-1.1]),
        tensor([0.1,0.2]),tensor(0.01),profile,trace), ValueError)
    reject("too_many_atoms", lambda:ndu_backup(tensor([-1.0]*65),
        tensor([0.0]*65),tensor(-0.01),profile,trace), ValueError)
    reject("rounded_beta_bound", lambda:Profile(**dict(BASE,
        bound=1.0+2.0**-52, beta=1.0-2.0**-53, rate_bound=0.0)), ValueError)
    reject("rounded_rate_bound", lambda:Profile(**dict(BASE,
        rho=0.1, lam=0.0, bound=3.0, rate_bound=0.30000000000000004)), ValueError)

    def second_order():
        y = tensor([-0.3,-1.4],True)
        value = ndu_backup(y,tensor([0.1,-0.2]),tensor(-0.01),profile,trace)
        first = torch.autograd.grad(value,y,create_graph=True)[0]
        torch.autograd.grad(first.sum(),y)
    reject("second_order_unsupported",second_order,RuntimeError)

    def overflow():
        local = Profile(delta=4.0,rho=2e-6,lam=0.0,beta=0.1,bound=4.0,rate_bound=0.0)
        y,logits,rate = tensor([-1.0,-1.0],True),tensor([0.0,0.0],True),tensor(0.0,True)
        value = ndu_backup(y,logits,rate,local,trace)
        torch.autograd.grad(value,(y,logits,rate),grad_outputs=tensor(1e308))
    reject("finite_upstream_product_overflow",overflow,ArithmeticError)
    overflow_row = records[-1]
    overflow_row["actual_core_rows"] = list(trace.records[-overflow_row["trace_records_added"]:])
    overflow_row["intended_backward_overflow_passed"] = (
        overflow_row.get("error") == "non-finite input gradient"
        and overflow_row["trace_records_added"] == 2
        and [(x["phase"],x["status"]) for x in overflow_row["actual_core_rows"]]
            == [("forward","SUCCEEDED"),("backward","FAILED")])
    if not overflow_row["intended_backward_overflow_passed"]:
        raise AssertionError("required finite-upstream backward overflow path absent")

    limited, attempts = Trace(maximum_calls=1), {"count": 0}
    def exhausted():
        for _ in range(2):
            attempts["count"] += 1
            ndu_backup(tensor([-1.0]),tensor([0.0]),tensor(-0.01),profile,limited)
    try:
        reject("diagnostic_trace_bound",exhausted,RuntimeError)
    finally:
        records[-1].update(separate_trace=list(limited.records), forward_attempts=attempts["count"],
            rejected_before_second_trace_row=bool(records[-1]["rejected"]
                and attempts["count"] == 2 and len(limited.records) == 1))
    limit_row = records[-1]
    limit_row["intended_limit_rejection_passed"] = (
        limit_row.get("error") == "bounded diagnostic trace exhausted"
        and limit_row["forward_attempts"] == 2
        and len(limit_row["separate_trace"]) == 1
        and limit_row["separate_trace"][0]["phase"] == "forward"
        and limit_row["separate_trace"][0]["status"] == "SUCCEEDED"
        and limit_row["rejected_before_second_trace_row"])
    if not limit_row["intended_limit_rejection_passed"]:
        raise AssertionError("required second-call diagnostic trace rejection absent")
    if len(records) != 10:
        raise AssertionError("fixed ten negative cases")


def run_all(report, trace, ref_trace, checkpoint):
    report["single_cases"] = []
    for case in CASES:
        report["stage"] = case["name"]
        row = dict(name=case["name"], atoms=len(case["y"]), profile=case["profile"],
                   inputs={k:case[k] for k in ("y","logits","rate")}, status="running")
        report["single_cases"].append(row)
        single_case(case, trace, ref_trace, row)
        checkpoint("case_"+case["name"], row)
    report["stage"] = "shared_parameter_chain"
    report["shared"] = dict(stages=3, shared_parameters=3, theta=SHARED_THETA,
                            profile=BASE, status="running")
    shared_case(trace, ref_trace, report["shared"])
    checkpoint("shared_parameter_chain", report["shared"])
    report["stage"] = "dependence_and_omission"
    report["dependence"] = dict(status="running")
    dependence_cases(trace, report["dependence"])
    checkpoint("dependence", report["dependence"])
    report["stage"] = "fixed_negative_cases"
    report["negative_cases"] = []
    negative_cases(trace, report["negative_cases"])
    checkpoint("negative_cases", report["negative_cases"])
    if len(ref_trace.roots) != 366:
        raise AssertionError("exact 366 independent Decimal scalar roots")
    report.update(stage="complete", passed=True, algebraic_cases=7,
        shared_stages=3, gradient_components_compared=172,
        scalar_values_compared=8, torch_gradcheck_cases=7,
        independent_reference_roots=len(ref_trace.roots), negative_cases_passed=10,
        core_trace_records=len(trace.records),
        model_calls=0, native_calls=0, parameter_updates=0,
        real_hcsn_content_training_performed=False,
        full_gradient_error_theorem_claim=False)
