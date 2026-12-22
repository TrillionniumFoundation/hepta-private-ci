"""Exact terminal-only box LP. Source preparation; no module-level experiment."""
from fractions import Fraction as F

MAX_BITS = 16384
MAX_TERMINALS = 27
MAX_ETA = 81


def need(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(x):
    need(type(x) is F, "exact Fraction required")
    need(abs(x.numerator).bit_length() <= MAX_BITS and x.denominator.bit_length() <= MAX_BITS,
         "Fraction bit cap; no truncation")
    return x


def pos(x):
    return max(F(0), x)


def exact_sum(values):
    result = F(0)
    for x in values:
        result = bounded(result + bounded(x))
    return result


def validate(rows, alpha):
    need(0 < len(rows) <= MAX_TERMINALS and type(alpha) is F and 0 <= alpha < 1,
         "terminal or alpha domain")
    bounded(alpha)
    need(len({r["key"] for r in rows}) == len(rows), "unique terminal cells")
    need(exact_sum(r["mass"] for r in rows) == 1, "terminal arrival mass")
    for r in rows:
        for key in ("mass", "fee", "correct"):
            bounded(r[key])
        need(r["mass"] >= 0 and r["fee"] >= 0 and 0 <= r["correct"] <= 1,
             "terminal row domain")
        need(type(r["can_commit"]) is bool, "fixed terminal support")
        if r["can_commit"] and r["mass"] > 0:
            need(r["correct"] >= F(1, 2), "frozen C nominal direction contract")


def enabled(row):
    # Mandatory prior rule: own-zero-mass cells always STOP, even if another
    # evaluation law later gives them positive mass.
    return row["can_commit"] and row["mass"] > 0


def payoff_pmf(rows, decisions):
    """Evaluate a frozen terminal policy under either law.

    Nominal zero-mass permissions belong to solve/verify_eta, not to the audit
    law's masses: a nominal-positive cell can have zero audit-law mass.
    """
    need(len(rows) == len(decisions), "decision axis")
    result = {}
    for row, x in zip(rows, decisions):
        bounded(x)
        need(0 <= x <= 1 and (row["can_commit"] or x == 0), "original STOP rule")
        mu, fee, q = row["mass"], row["fee"], row["correct"]
        need(mu >= 0 and fee >= 0 and 0 <= q <= 1, "evaluation row domain")
        for payoff, mass in ((-fee, mu * (1 - x)),
                             (1 - fee, mu * x * q),
                             (-1 - fee, mu * x * (1 - q))):
            payoff, mass = bounded(payoff), bounded(mass)
            if mass:
                result[payoff] = bounded(result.get(payoff, F(0)) + mass)
    need(exact_sum(result.values()) == 1, "complete payoff PMF")
    return result


def mean(pmf):
    return exact_sum(bounded(r * m) for r, m in pmf.items())


def hinge(pmf, eta):
    return exact_sum(bounded(m * pos(-r - eta)) for r, m in pmf.items())


def cvar(pmf, alpha):
    remaining, tail = 1 - alpha, F(0)
    for reward, mass in sorted(pmf.items()):  # lowest payoff first
        take = min(remaining, mass)
        tail = bounded(tail - take * reward)
        remaining = bounded(remaining - take)
        if remaining == 0:
            break
    need(remaining == 0, "complete tail mass")
    return bounded(tail / (1 - alpha))


def coefficients(rows, eta):
    a, d = [], []
    h0 = F(0)
    for row in rows:
        mu, fee, q = row["mass"], row["fee"], row["correct"]
        stop = pos(fee - eta)
        h0 = bounded(h0 + mu * stop)
        if enabled(row):
            a.append(bounded(mu * (2 * q - 1)))
            commit = bounded(q * pos(fee - 1 - eta) + (1 - q) * pos(fee + 1 - eta))
            d.append(bounded(mu * (commit - stop)))
        else:
            a.append(F(0))
            d.append(F(0))
    return a, d, h0


def solve_eta(rows, alpha, cap, eta):
    bounded(eta)
    a, d, h0 = coefficients(rows, eta)
    budget = bounded((1 - alpha) * (cap - eta) - h0)
    minimum_resource = exact_sum(min(F(0), x) for x in d)
    minimum_eta_risk = bounded(eta + (h0 + minimum_resource) / (1 - alpha))
    if budget < minimum_resource:
        return dict(eta=eta, feasible=False, budget=budget,
                    minimum_resource=minimum_resource, minimum_eta_risk=minimum_eta_risk)
    x = [F(0)] * len(rows)
    for i in range(len(rows)):
        if d[i] < 0 or (d[i] == 0 and a[i] > 0):
            x[i] = F(1)
    remaining = bounded(budget - exact_sum(bounded(di * xi) for di, xi in zip(d, x)))
    eligible = [i for i in range(len(rows)) if d[i] > 0 and a[i] > 0]
    eligible.sort(key=lambda i: (-bounded(a[i] / d[i]), i))
    for i in eligible:
        x[i] = bounded(min(F(1), remaining / d[i]))
        remaining = bounded(remaining - d[i] * x[i])
        if remaining == 0:
            break
    fractional = [i for i, xi in enumerate(x) if 0 < xi < 1]
    need(len(fractional) <= 1 and remaining >= 0, "box vertex and budget")
    unfilled = [i for i in eligible if x[i] < 1]
    lam = (bounded(a[fractional[0]] / d[fractional[0]]) if fractional else
           max((bounded(a[i] / d[i]) for i in unfilled), default=F(0)))
    base_mean = -exact_sum(bounded(r["mass"] * r["fee"]) for r in rows)
    primal = bounded(base_mean + exact_sum(bounded(ai * xi) for ai, xi in zip(a, x)))
    dual = bounded(base_mean + lam * budget + exact_sum(pos(ai - lam * di) for ai, di in zip(a, d)))
    need(primal == dual and lam * remaining == 0, "exact box LP primal/dual")
    used_resource = bounded(budget - remaining)
    eta_risk = bounded(eta + (h0 + used_resource) / (1 - alpha))
    need(eta_risk <= cap, "fixed-eta feasible risk upper bound")
    return dict(eta=eta, feasible=True, decisions=x, mean=primal,
                eta_risk=eta_risk, budget=budget, used_resource=used_resource,
                lambda_value=lam, dual=dual, fractional_cells=fractional,
                minimum_resource=minimum_resource, minimum_eta_risk=minimum_eta_risk)


def verify_eta(rows, alpha, cap, item):
    """Witness check from realized losses; no sorting/greedy solve."""
    validate(rows, alpha)
    bounded(cap)
    need(type(item["feasible"]) is bool, "exact feasibility flag")
    for field in ("eta", "budget", "minimum_resource", "minimum_eta_risk"):
        bounded(item[field])
    eta = item["eta"]
    base_reward, base_hinge, gains, costs = F(0), F(0), [], []
    for row in rows:
        mu, f, q = row["mass"], row["fee"], row["correct"]
        base_reward = bounded(base_reward - mu * f)
        stop_h = pos(f - eta)
        base_hinge = bounded(base_hinge + mu * stop_h)
        if enabled(row):
            gains.append(bounded(mu * (q * (1 - f) + (1 - q) * (-1 - f) + f)))
            costs.append(bounded(mu * (q * pos(-(1 - f) - eta) +
                                      (1 - q) * pos(-(-1 - f) - eta) - stop_h)))
        else:
            gains.append(F(0))
            costs.append(F(0))
    budget = bounded((1 - alpha) * (cap - eta) - base_hinge)
    minimum = exact_sum(min(F(0), x) for x in costs)
    need(item["minimum_resource"] == minimum and
         item["minimum_eta_risk"] == eta + (base_hinge + minimum) / (1 - alpha),
         "minimum fixed-eta risk witness")
    if not item["feasible"]:
        need(budget < minimum and item["minimum_resource"] == minimum and item["budget"] == budget,
             "infeasibility lower bound")
        return
    x = item["decisions"]
    need(type(x) is list and len(x) == len(rows), "complete exact decision axis")
    for t in x:
        bounded(t)
    for field in ("mean", "eta_risk", "used_resource", "lambda_value", "dual"):
        bounded(item[field])
    lam = item["lambda_value"]
    need(lam >= 0 and all(0 <= t <= 1 for t in x), "dual and box domain")
    need(all(enabled(r) or t == 0 for r, t in zip(rows, x)), "fixed STOP witness")
    used = exact_sum(bounded(c * t) for c, t in zip(costs, x))
    reward = bounded(base_reward + exact_sum(bounded(g * t) for g, t in zip(gains, x)))
    upper = bounded(base_reward + lam * budget + exact_sum(pos(g - lam * c) for g, c in zip(gains, costs)))
    need(used <= budget and reward == upper == item["mean"] == item["dual"],
         "global LP support equality")
    need(item["used_resource"] == used, "saved resource identity")
    need(lam * (budget - used) == 0 and item["budget"] == budget, "resource complementarity")
    for gain, cost, t in zip(gains, costs, x):
        reduced = bounded(gain - lam * cost)
        need((reduced >= 0 or t == 0) and (reduced <= 0 or t == 1), "box complementarity")
    need(item["eta_risk"] == eta + (base_hinge + used) / (1 - alpha) <= cap,
         "realized-payoff hinge identity")
    actual_fractional = [i for i, t in enumerate(x) if 0 < t < 1]
    need(len(actual_fractional) <= 1, "one fractional control witness")
    need(item["fractional_cells"] == actual_fractional,
         "saved fractional-cell identity")


def solve(rows, alpha, cap, emit=None, eta_limit=MAX_ETA):
    validate(rows, alpha)
    bounded(cap)
    atoms = sorted({r["fee"] + d for r in rows
                    for d in ((F(-1), F(0), F(1)) if r["can_commit"] else (F(0),))})
    need(len(atoms) <= MAX_ETA and type(eta_limit) is int and 0 <= eta_limit <= MAX_ETA,
         "finite eta cap")
    best, summaries = None, []
    for eta in atoms[:eta_limit]:
        item = solve_eta(rows, alpha, cap, eta)
        verify_eta(rows, alpha, cap, item)
        summaries.append(item)
        if emit is not None:
            emit(item)
        if item["feasible"] and (best is None or item["mean"] > best["mean"]):
            best = dict(item)  # first eta and greedy row order retain exact ties
    complete = len(summaries) == len(atoms)
    unconstrained_upper = bounded(-exact_sum(r["mass"] * r["fee"] for r in rows) +
        exact_sum(r["mass"] * (2 * r["correct"] - 1) for r in rows if enabled(r)))
    status = "OPTIMAL" if complete and best is not None else "INFEASIBLE" if complete else "INCOMPLETE"
    risk_floor = min((x["minimum_eta_risk"] for x in summaries), default=None)
    if complete:
        need((risk_floor > cap) == (best is None), "global family feasibility identity")
    saved_payoff = None
    if best is not None:
        pmf = payoff_pmf(rows, best["decisions"])
        best["cvar"] = cvar(pmf, alpha)
        need(mean(pmf) == best["mean"] and best["cvar"] <= best["eta_risk"] <= cap,
             "selected complete-payoff identity")
        saved_payoff = [dict(payoff=r, mass=m) for r, m in sorted(pmf.items())]
    return dict(status=status, best=best, eta_count=len(atoms), eta_completed=len(summaries),
                eta_witnesses=summaries,
                exact_minimum_family_CVaR=risk_floor if complete else None,
                selected_complete_payoff=saved_payoff,
                feasible_lower_bound=None if best is None else best["mean"],
                upper_bound=(None if status == "INFEASIBLE" else best["mean"]
                             if status == "OPTIMAL" else unconstrained_upper),
                information_collection_or_stopping_changes=0)
