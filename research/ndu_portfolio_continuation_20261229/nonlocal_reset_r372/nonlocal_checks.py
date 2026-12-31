"""Frozen one-dimensional nonlocal fixtures and independent algebraic checks."""
from fractions import Fraction as F


def q(value):
    if type(value) not in (int, str, F):
        raise ValueError("exact rational fixture required")
    return F(value)


def regular_data(nu, xi, z, lambdas, jumps, beta, step, sqrt_step, risk_delta):
    nu, xi, lambdas, jumps = [tuple(map(q, seq)) for seq in (nu, xi, lambdas, jumps)]
    z, beta, step, sqrt_step, risk_delta = map(q, (z, beta, step, sqrt_step, risk_delta))
    if len(nu) != 2 or len(nu) != len(xi) or min(nu) <= 0 or sum(nu) != 1:
        raise ValueError("this fixed qualification uses two positive normalized regular branches")
    if sum((p * x for p, x in zip(nu, xi)), F(0)) != 0:
        raise ValueError("zero regular first moment")
    if sum((p * x * x for p, x in zip(nu, xi)), F(0)) != 1:
        raise ValueError("unit one-dimensional regular covariance")
    if len(lambdas) != len(jumps) or len(lambdas) > 1 or any(lam <= 0 for lam in lambdas):
        raise ValueError("this fixed qualification uses at most one positive jump; delete zero branches")
    intensity = sum(lambdas)
    if beta <= 0 or step <= 0 or intensity * step >= 1:
        raise ValueError("beta>0 and positive regular probability mass")
    if sqrt_step <= 0 or sqrt_step * sqrt_step != step:
        raise ValueError("exact positive step square root")
    if risk_delta != step:
        raise ValueError("this consistency profile requires risk delta=time step")
    regular_mass = 1 - intensity * step
    probabilities = tuple(regular_mass * p for p in nu) + tuple(step * lam for lam in lambdas)
    values = tuple(sqrt_step * z * x for x in xi) + jumps
    return {"p": probabilities, "values": values, "nu": nu, "xi": xi, "z": z,
            "lambdas": lambdas, "jumps": jumps, "beta": beta, "delta": step,
            "sqrt_step": sqrt_step, "regular_mass": regular_mass}


def cases(spec):
    output = []
    for family in spec["families"]:
        for k in spec["k_values"]:
            if type(k) is not int or not 1 <= k <= 12:
                raise ValueError("fixed k in 1..12")
            step, root = F(1, 4 ** k), F(1, 2 ** k)
            case = regular_data(spec["nu"], spec["xi"], family["z"], family["lambdas"],
                                family["jumps"], spec["beta"], step, root, step)
            case.update(id=family["id"] + "_k" + str(k).zfill(2), family=family["id"], k=k,
                        limit=q(family["limit"]), limit_u=q(family["limit_u"]))
            output.append(case)
    return output


def finite_row(case, result, check):
    key = case["id"]
    c = lambda name, condition: check(key + ":" + name, condition)
    p, y = case["p"], case["values"]
    delta, z, root = case["delta"], case["z"], case["sqrt_step"]
    c("same-frozen-input", result["p"] == p and result["values"] == y
      and result["beta"] == case["beta"] and result["delta"] == delta)
    c("complete-law", all(pi > 0 for pi in p) and sum(p) == 1)
    mean = sum((pi * yi for pi, yi in zip(p, y)), F(0))
    variance = sum((pi * yi * yi for pi, yi in zip(p, y)), F(0)) - mean * mean
    c("independent-moments", result["mean"] == mean and result["variance"] == variance)
    low, high = result["value"]
    c("value-enclosure-width", low <= high and high - low <= F(1, 1 << 48))
    old = result["original_value"]
    psi = (1 + (mean - old[1]) / delta, 1 + (mean - old[0]) / delta)
    c("original-radical-enclosure", 0 <= psi[0] <= psi[1]
      and psi[0] ** 2 <= 1 + variance / delta <= psi[1] ** 2)
    probabilities = result["feasible_q"]
    chi = sum((qi * qi / pi for pi, qi in zip(p, probabilities)), F(0)) - 1
    c("feasible-risk-probabilities", min(probabilities) >= 0 and sum(probabilities) == 1
      and chi == result["chi_square"] and 0 <= chi < delta)
    eta = tuple(qi / delta for qi in probabilities[2:])
    h = sum(eta)
    v = tuple((qr / nr - (1 - delta * h)) / root
              for qr, nr in zip(probabilities[:2], case["nu"]))
    u = sum((nr * vr * x for nr, vr, x in zip(case["nu"], v, case["xi"])), F(0))
    regular_energy = sum((nr * vr * vr for nr, vr in zip(case["nu"], v)), F(0))
    intensity = sum(case["lambdas"])
    scaled_energy = ((regular_energy + delta * (intensity - h) ** 2) / case["regular_mass"]
                     + sum(((e - lam) ** 2 / lam for e, lam in zip(eta, case["lambdas"])), F(0)))
    c("exact-normalization-energy", sum((nr * vr for nr, vr in zip(case["nu"], v)), F(0)) == 0
      and chi / delta == scaled_energy)
    scaled = low / delta, high / delta
    qb = result["q_bounds"]
    u_bounds = (qb[1][0] - qb[0][1]) / root, (qb[1][1] - qb[0][0]) / root
    if not case["lambdas"]:
        c("local-original-feasible", result["original_optimizer_nonnegative"] is True)
        c("local-exact-value", scaled[0] <= F(-1, 4) <= scaled[1]
          and old == (F(-1, 4) * delta,) * 2)
        c("local-exact-drift", u == F(-3, 5) and u_bounds[0] <= u <= u_bounds[1])
    else:
        lam, d = case["lambdas"][0], case["jumps"][0]
        mass = case["regular_mass"]
        c("original-jump-negative", result["original_optimizer_nonnegative"] is False
          and (d - mean) ** 2 > 1 + variance / delta)
        c("jump-active-face", probabilities[2] == 0 and qb[2] == (F(0), F(0))
          and 2 in result["guaranteed_zero"] and eta == (F(0),))
        radical = (1 - lam / mass) * (1 + mass * z * z)
        finite_sqrt = 1 - scaled[1], 1 - scaled[0]
        c("finite-active-analytic-value", 0 <= finite_sqrt[0] <= finite_sqrt[1]
          and finite_sqrt[0] ** 2 <= radical <= finite_sqrt[1] ** 2)
        c("whole-range-one-sided-rate", case["limit"] <= scaled[0] <= scaled[1] <= case["limit"] + delta)
        if z == 0:
            c("zero-diffusion-drift", u == 0 and u_bounds[0] <= 0 <= u_bounds[1])
        else:
            drift_square = mass * (mass - lam) / (1 + mass * z * z)
            drift_sqrt = -u_bounds[1] / z, -u_bounds[0] / z
            c("finite-active-analytic-drift", 0 <= drift_sqrt[0] <= drift_sqrt[1]
              and drift_sqrt[0] ** 2 <= drift_square <= drift_sqrt[1] ** 2)
            c("drift-limit-rate", case["limit_u"] <= u_bounds[0] <= u_bounds[1] <= case["limit_u"] + delta)
        original_scaled = old[0] / delta, old[1] / delta
        positive_exception = case["family"] == "reset_zero" and case["k"] == 1
        c("original-finite-sign", original_scaled[0] > 0 if positive_exception else original_scaled[1] < 0)
    return {"scaled_value": scaled, "limit": case["limit"], "finite_minus_limit": (
                scaled[0] - case["limit"], scaled[1] - case["limit"]),
            "feasible_eta": eta, "feasible_v": v, "feasible_u": u, "true_u_bounds": u_bounds,
            "scaled_chi": chi / delta, "normalization_corrected_energy": scaled_energy,
            "scope": "saved row algebra and analytic finite-branch certificates"}


def closed_row(case, result, check):
    c = lambda name, condition: check("closed:" + case["id"] + ":" + name, condition)
    beta = q(case["beta"])
    z, lam, jumps = [tuple(map(q, case[key])) for key in ("z", "lambdas", "jumps")]
    c("active-prefix", result["active_including_ties"] == tuple(case["active"])
      and result["root_bisections"] == 0 and result["sqrt_enclosures"] in (0, 1))
    if case.get("irrational"):
        sl, su = result["s"]
        c("irrational-s-square", 0 < sl <= su and sl * sl <= F(3, 8) <= su * su)
        lo, hi = result["value"]
        c("irrational-value-square", 0 <= 1 - hi <= 1 - lo
          and (1 - hi) ** 2 <= F(3, 2) <= (1 - lo) ** 2)
        c("irrational-gradient-interface", result["gradient_z"] == result["u"]
          and result["gradient_d"] == result["eta"] and result["eta"] == ((F(0), F(0)),))
        return
    s, expected_value = q(case["s"]), q(case["value"])
    u = tuple(-s * zz for zz in z)
    eta = tuple(ll * max(F(0), 1 - s * dd) for ll, dd in zip(lam, jumps))
    c("explicit-value-contained", result["value"][0] <= expected_value <= result["value"][1]
      and result["s"][0] <= s <= result["s"][1])
    c("explicit-u-eta-contained", all(a <= x <= b for (a, b), x in zip(result["u"], u))
      and all(a <= x <= b for (a, b), x in zip(result["eta"], eta)))
    if beta == 0:
        c("mean-limit-no-division", expected_value == sum((ll * dd for ll, dd in zip(lam, jumps)), F(0))
          and result["gradient_beta"] is None)
        return
    energy = sum((x * x for x in u), F(0)) + sum(((ee - ll) ** 2 / ll for ee, ll in zip(eta, lam)), F(0))
    c("exact-scalar-energy", s > 0 and energy + s * s == beta * beta and energy < beta * beta)
    c("exact-kkt", all(zz + uu / s == 0 for zz, uu in zip(z, u))
      and all((dd + (ee - ll) / (ll * s) == 0) if ee > 0 else (dd - 1 / s >= 0)
              for ll, dd, ee in zip(lam, jumps, eta)))
    c("exact-primal-value", expected_value == sum((uu * zz for uu, zz in zip(u, z)), F(0))
      + sum((ee * dd for ee, dd in zip(eta, jumps)), F(0)) + beta - s)
    lambda_gradient = tuple((1 - (ee / ll) ** 2) / (2 * s) for ll, ee in zip(lam, eta))
    c("complete-first-gradients", all(a <= v <= b for (a, b), v in zip(result["gradient_lambda"], lambda_gradient))
      and result["gradient_beta"][0] <= 1 - beta / s <= result["gradient_beta"][1]
      and result["gradient_z"] == result["u"] and result["gradient_d"] == result["eta"])
    c("tie-interface", result["ties"] == tuple(case.get("ties", [])))


def negative_cases(check, before_case=None):
    base = {"nu": ("1/2", "1/2"), "xi": (-1, 1), "z": "3/4", "lambdas": ("7/16",),
            "jumps": (4,), "beta": 1, "step": "1/4", "sqrt_step": "1/2", "risk_delta": "1/4"}
    changes = (
        ("nonpositive-regular-weight", {"nu": (0, 1)}),
        ("nonzero-regular-mean", {"xi": (0, 2)}),
        ("incorrect-regular-covariance", {"xi": (-2, 2)}),
        ("undeleted-zero-intensity", {"lambdas": (0,)}),
        ("nonpositive-regular-mass", {"step": 4, "sqrt_step": 2, "risk_delta": 4}),
        ("wrong-step-square-root", {"sqrt_step": "1/3"}),
        ("risk-clock-mismatch", {"risk_delta": 1}),
        ("zero-beta-in-positive-beta-profile", {"beta": 0}),
    )
    for name, patch in changes:
        if before_case is not None:
            before_case(name)
        try:
            regular_data(**{**base, **patch})
        except ValueError:
            check("negative:" + name, True)
        else:
            check("negative:" + name, False)
