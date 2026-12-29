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


def compare(actual, expected, absolute, relative):
    with localcontext() as context:
        context.prec = reference.PRECISION
        records = []
        for index, (value, target) in enumerate(zip(actual, expected)):
            if not math.isfinite(value):
                raise ArithmeticError("nonfinite compared derivative or value")
            error = abs(Decimal.from_float(value) - target)
            allowed = Decimal.from_float(absolute) + Decimal.from_float(relative) * abs(target)
            records.append(dict(index=index, actual=value, reference=str(target),
                                absolute_error=str(error), allowed=str(allowed), passed=error <= allowed))
        if len(actual) != len(expected) or not all(row["passed"] for row in records):
            raise AssertionError("independent full-objective comparison failed")
        return records

def single_case(case, trace, ref_trace):
    profile = Profile(**case["profile"])
    y, logits, rate = [tensor(case[k], True) for k in ("y", "logits", "rate")]
    value = ndu_backup(y, logits, rate, profile, trace)
    gradients = torch.autograd.grad(value, (y, logits, rate))
    actual = gradients[0].tolist() + gradients[1].tolist() + [float(gradients[2])]
    size = y.numel()
    reference_value = reference.backup(case["y"], case["logits"], case["rate"], asdict(profile), ref_trace)
    vector = case["y"] + case["logits"] + [case["rate"]]
    expected = reference.finite_difference(
        lambda v: reference.backup(v[:size], v[size:2*size], v[-1], asdict(profile), ref_trace), vector)
    values = compare([float(value.detach())], [reference_value], GATES["value_absolute"], 0.0)
    derivatives = compare(actual, expected, GATES["derivative_absolute"], GATES["derivative_relative"])
    mass = float(gradients[0].sum())
    if (float(gradients[0].min()) < -2e-13 or
            mass > 1/(1+profile.delta*(profile.rho-profile.lam))+2e-13 or
            abs(float(gradients[1].sum())) > GATES["logit_sum_absolute"]):
        raise AssertionError("monotonicity, mass or probability tangent diagnostic")
    checked = None
    if case["gradcheck"]:
        checked = torch.autograd.gradcheck(
            lambda a,b,c: ndu_backup(a,b,c,profile,trace), (y,logits,rate),
            eps=GATES["gradcheck_eps"], atol=GATES["gradcheck_atol"],
            rtol=GATES["gradcheck_rtol"], raise_exception=True, fast_mode=False)
        if checked is not True:
            raise AssertionError("torch gradcheck failed")
    return dict(name=case["name"], atoms=size, profile=asdict(profile), value=values,
                derivatives=derivatives, gradcheck=checked,
                continuation_mass=mass, logit_gradient_sum=float(gradients[1].sum()))

def shared_objective(theta, profile, trace):
    last = ndu_backup(torch.stack((-0.7+0.1*theta[0], -1.1+0.15*theta[1], -0.2-0.05*theta[2])),
        torch.stack((theta[0], -theta[1], 0.2*theta[2])), -0.01+0.002*theta[2], profile, trace)
    middle = ndu_backup(torch.stack((last, -0.6+0.08*theta[0])),
        torch.stack((0.1*theta[1], -0.2*theta[2])), -0.008+0.001*theta[1], profile, trace)
    return ndu_backup(torch.stack((middle, -0.4+0.05*theta[2])),
        torch.stack((-0.3*theta[0], 0.25*theta[1])), -0.006+0.001*theta[0], profile, trace)


def shared_case(trace, ref_trace):
    profile = Profile(**BASE)
    theta = tensor(SHARED_THETA, True)
    value = shared_objective(theta, profile, trace)
    gradient = torch.autograd.grad(value, theta)[0]
    target = reference.shared_parameter_objective(SHARED_THETA, BASE, ref_trace)
    expected = reference.finite_difference(
        lambda t: reference.shared_parameter_objective(t, BASE, ref_trace), SHARED_THETA)
    values = compare([float(value.detach())], [target], GATES["value_absolute"], 0.0)
    derivatives = compare(gradient.tolist(), expected, GATES["derivative_absolute"], GATES["derivative_relative"])
    checked = torch.autograd.gradcheck(lambda t:shared_objective(t, profile, trace),
        (theta,), eps=GATES["gradcheck_eps"], atol=GATES["gradcheck_atol"],
        rtol=GATES["gradcheck_rtol"], raise_exception=True, fast_mode=False)
    if checked is not True:
        raise AssertionError("shared parameter gradcheck")
    return dict(stages=3, shared_parameters=3, value=values, derivatives=derivatives,
                gradcheck=checked, continuation_probability_rate_paths_all_present=True)


def dependence_cases(trace):
    profile = Profile(**BASE)
    theta = tensor([0.2, -0.1], True)
    y, rate = tensor([-0.25, -1.5], True), tensor(-0.01, True)
    full = ndu_backup(y, theta, rate, profile, trace)
    gradient = torch.autograd.grad(full, theta)[0]
    fixed = ndu_backup(y, theta.detach(), rate, profile, trace)
    omitted = torch.autograd.grad(fixed, theta, allow_unused=True)[0]
    if omitted is not None or float(gradient.abs().max()) <= GATES["probability_omission_minimum"]:
        raise AssertionError("missing probability derivative counterexample")
    content = tensor([0.4], True)
    constant_graph = ndu_backup(y, tensor([0.1, 0.2]), rate, profile, trace)
    disconnected = torch.autograd.grad(constant_graph, content, allow_unused=True)[0]
    if disconnected is not None:
        raise AssertionError("content-independent graph has no content gradient")
    return dict(full_probability_gradient=gradient.tolist(), detached_probability_gradient=None,
                disconnected_content_gradient=None, none_means_unconnected_not_missing_measurement=True)

def negative_cases(trace):
    profile = Profile(**BASE)
    records = []

    def reject(name, operation, expected_type):
        before = len(trace.records)
        try:
            operation()
        except expected_type as error:
            records.append(dict(name=name, error_type=type(error).__name__,
                error=str(error)[:240], trace_records_added=len(trace.records)-before,
                rejected=True))
        else:
            raise AssertionError("required rejection absent: "+name)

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
        bound=1.0+2.0**-52, beta=1.0-2.0**-53)), ValueError)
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

    limited = Trace(maximum_calls=1)
    def exhausted():
        for _ in range(2):
            ndu_backup(tensor([-1.0]),tensor([0.0]),tensor(-0.01),profile,limited)
    reject("diagnostic_trace_bound",exhausted,RuntimeError)
    records[-1]["separate_trace"] = list(limited.records)
    records[-1]["forward_attempts"] = 2
    records[-1]["rejected_before_second_trace_row"] = True
    if len(records) != 10:
        raise AssertionError("fixed ten negative cases")
    return records

def run_all(report, trace, ref_trace, checkpoint):
    report["single_cases"] = []
    for case in CASES:
        report["stage"] = case["name"]
        row = single_case(case, trace, ref_trace)
        report["single_cases"].append(row)
        checkpoint("case_"+case["name"], row)
    report["stage"] = "shared_parameter_chain"
    report["shared"] = shared_case(trace, ref_trace)
    checkpoint("shared_parameter_chain", report["shared"])
    report["stage"] = "dependence_and_omission"
    report["dependence"] = dependence_cases(trace)
    checkpoint("dependence", report["dependence"])
    report["stage"] = "fixed_negative_cases"
    report["negative_cases"] = negative_cases(trace)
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
