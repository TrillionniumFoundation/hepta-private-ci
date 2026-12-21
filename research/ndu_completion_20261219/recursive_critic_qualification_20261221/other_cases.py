"""Predeclared H/N/U Fraction cases; generated only after future execution approval."""
from fractions import Fraction as F
from itertools import product
from exact_math import absolute_interval, log_interval


def test(name, passed, **evidence):
    return {"name": name, "passed": bool(passed), "evidence": evidence}


def matrix_cases():
    distributions = ((F(1, 2), F(1, 2)), (F(1, 4), F(3, 4)),
                     (F(1, 4), F(1, 4), F(1, 2)))
    for pi, p in enumerate(distributions):
        for risk in (F(1, 2), F(1), F(2)):
            case = "H_" + str(pi) + "_" + str(risk)
            n = len(p)
            q = (F(1, n),) * n
            score = (F(-1), F(1)) if n == 2 else (F(-1), F(0), F(1))
            witness = tuple(a / b for a, b in zip(p, q))
            hessian = tuple(tuple(-risk * ((p[i] if i == j else 0) - p[i] * p[j])
                                   for j in range(n)) for i in range(n))
            checks = [test("positive_mass_and_realizable_score",
                min(p) > 0 and min(q) > 0 and sum(p) == sum(q) == 1
                and sum(a * b for a, b in zip(q, score)) == 0
                and tuple(a * b for a, b in zip(q, witness)) == p,
                p=p, q=q, score=score, exponential_witness=witness)]
            records, norms = [], []
            for ordinal, signs in enumerate(product((F(-1), F(1)), repeat=n)):
                hu = tuple(sum((h * u for h, u in zip(row, signs)), F(0)) for row in hessian)
                norm = sum(map(abs, hu), F(0))
                ms = sum((a * b for a, b in zip(p, score)), F(0))
                mu = sum((a * b for a, b in zip(p, signs)), F(0))
                cov = sum((a * s * u for a, s, u in zip(p, score, signs)), F(0)) - ms * mu
                diameter_bound = (max(score) - min(score)) / 2
                records.append({"kind": "direction", "case": case, "ordinal": ordinal,
                                "u": signs, "H_u": hu, "norm1": norm,
                                "covariance": cov, "risk": risk, "diameter_bound": diameter_bound})
                norms.append(norm)
                checks.append(test("direction_" + str(ordinal) + "_hessian", norm <= risk,
                                   norm=norm, upper=risk))
                checks.append(test("direction_" + str(ordinal) + "_covariance",
                                   abs(cov) <= diameter_bound, absolute=abs(cov), upper=diameter_bound))
            if pi == 0:
                checks.append(test("balanced_two_point_sharp", max(norms) == risk,
                                   maximum=max(norms), risk=risk))
            yield {"id": case, "checks": checks, "records": records,
                   "data": {"H": hessian, "p": p, "q": q, "score": score, "risk": risk}}


def counterexample_cases():
    for epsilon in (F(1, 2), F(1, 4), F(1, 8)):
        error, approximate_gradient = 1 / epsilon, 1 - 1 / epsilon
        case = "N_value_not_derivative_" + str(epsilon)
        data = {"kind": "counterexample", "case": case, "epsilon": epsilon,
                "value_envelope": epsilon, "derivative_error_at_zero": error,
                "true_gradient": F(1), "critic_gradient_at_zero": approximate_gradient,
                "analytic_identities_used": ["sin(0)=0", "cos(0)=1", "|sin(x)|<=1"],
                "trigonometric_evaluations": 0}
        yield {"id": case, "data": data, "records": [data], "checks": [
            test("envelope_and_derivative_scale", 0 < epsilon < 1 and epsilon * error == 1,
                 envelope=epsilon, derivative_error=error),
            test("wrong_ascent_direction", approximate_gradient < 0
                 and abs(approximate_gradient - 1) == error,
                 critic_gradient=approximate_gradient)]}
    q, dq, truth, critic = (F(1, 2), F(1, 2)), (F(1), F(-1)), (F(1), F(1)), (F(1), F(2))
    z = sum(a * b for a, b in zip(q, critic))
    zg = sum(a * b for a, b in zip(dq, critic))
    ghat = -zg / z
    gtrue = -sum(a * b for a, b in zip(dq, truth)) / sum(a * b for a, b in zip(q, truth))
    k = -sum(a * b for a, b in zip(dq, critic)) / z
    leaf_gradients, leaf_rho = (F(0), F(0)), (F(0), F(0))
    alpha = tuple(a * b / z for a, b in zip(q, critic))
    rho = ghat - k - sum(a * b for a, b in zip(alpha, leaf_gradients))
    value_error = absolute_interval(log_interval(F(1, 2)))
    data = {"kind": "counterexample", "case": "N_missing_value_coupling",
            "q": q, "dq": dq, "true_child_witness": truth, "critic_child_witness": critic,
            "critic_parent_witness": z, "parent_value_residual": F(0),
            "parent_gradient_residual": rho, "leaf_gradient_residuals": leaf_rho,
            "true_root_gradient": gtrue, "critic_root_gradient": ghat,
            "nonzero_child_value_error_interval": value_error}
    yield {"id": data["case"], "data": data, "records": [data], "checks": [
        test("zero_parent_and_leaf_gradient_residuals", rho == 0 and all(v == 0 for v in leaf_rho),
             parent_rho=rho, leaf_rho=leaf_rho),
        test("nonzero_root_error_requires_value_coupling", gtrue == 0 and ghat == F(2, 3)
             and value_error[0] > 0, root_error=abs(ghat - gtrue), child_value_error=value_error)]}


def update_cases():
    errors = (F(-3, 4), F(-1, 4), F(0), F(1, 4), F(3, 4))
    configs = [(mode, F(0), e, eta) for mode in ("unconstrained", "projected_interval")
               for e in errors for eta in (F(1, 2), F(1), F(3, 2))]
    configs.append(("projected_zero_step", F(1, 4), F(0), F(1)))
    for index, (mode, w, error, eta) in enumerate(configs):
        gradient = F(1, 2) - w
        ghat, bound = gradient + error, abs(error)
        proposed = w + eta * ghat
        updated = proposed if mode == "unconstrained" else min(F(1, 4), max(F(-1, 4), proposed))
        step = updated - w
        before, after = -(w - F(1, 2)) ** 2 / 2, -(updated - F(1, 2)) ** 2 / 2
        gain = after - before
        c11 = ghat * step - bound * abs(step) - step * step / 2
        c13 = (1 / eta - F(1, 2)) * step * step - bound * abs(step)
        accepted = c11 >= 0
        projection_ok = ghat * step >= step * step / eta and c13 <= c11
        if mode == "unconstrained":
            projection_ok = projection_ok and ghat * step == step * step / eta and c11 == c13
        data = {"kind": "update", "case": "U_" + str(index), "mode": mode,
                "w": w, "eta": eta, "gradient": gradient, "gradient_error": error,
                "critic_gradient": ghat, "E": bound, "proposed": proposed, "updated": updated,
                "step": step, "J_before": before, "J_after": after, "actual_gain": gain,
                "C11": c11, "C13": c13, "accepted": accepted,
                "actual_negative": gain < 0, "positive_but_rejected": gain > 0 and not accepted,
                "model_parameter_updates": 0}
        yield {"id": data["case"], "data": data, "records": [data], "checks": [
            test("gradient_error_envelope", abs(ghat - gradient) <= bound,
                 actual=abs(ghat - gradient), bound=bound),
            test("smooth_gain_bound", gain >= c11, actual_gain=gain, lower=c11),
            test("projection_inequality_and_weaker_bound", projection_ok,
                 dot=ghat * step, norm2_over_eta=step * step / eta, C11=c11, C13=c13),
            test("accepted_implies_nonnegative_gain", not accepted or gain >= 0,
                 accepted=accepted, gain=gain)]}
