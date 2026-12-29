"""Four-coordinate late water levels on an absolute state domain [0,L]."""
from fractions import Fraction
import math
import sys

WATER_STEPS = 48


def curve(state, alpha, length):
    denominator = -math.expm1(-alpha*length)
    return (-math.expm1(-alpha*state)/denominator,
            (alpha/denominator)*math.exp(-alpha*state))


def marginal(state, alpha, length, target):
    value, slope = curve(state, alpha, length)
    return 2*(target-value)*slope


def threshold(alpha, length, target, price):
    values = (alpha, length, target, price)
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for v in values):
        raise ValueError("finite scalar threshold inputs required")
    if not 1 <= length <= 4 or not 0 < alpha*length < math.log(2) or not 0 <= target <= 1 or price < 0:
        raise ValueError("declared scalar state/target/price domain required")
    denominator = -math.expm1(-alpha*length)
    if denominator <= 0:
        raise ArithmeticError("unrepresentable threshold normalization")
    m0 = 2*(alpha/denominator)*target
    record = {"alpha": alpha, "length": length, "target": target, "price": price,
              "marginal_zero": m0, "formal_interval": False}
    if target == 0:
        return {**record, "share": 0.0, "case": "zero_target"}
    if not math.isfinite(m0) or m0 <= 0:
        raise ArithmeticError("positive target marginal is not representable")
    if price >= m0:
        return {**record, "share": 0.0, "case": "no_service"}
    if target == 1 and price == 0:
        return {**record, "share": float(length), "case": "absolute_domain_endpoint"}
    a_target, q = target*denominator, price/m0
    ratio = 2*(1-q)/(1+a_target+math.hypot(1-a_target, math.sqrt(4*a_target*q)))
    u = a_target*ratio
    log_ratio = 1.0 if u == 0 else -math.log1p(-u)/u
    share = (target*(denominator/alpha))*ratio*log_ratio
    tolerance = 32*sys.float_info.epsilon*length
    if not math.isfinite(share) or not -tolerance <= share <= length+tolerance:
        error = ArithmeticError("threshold left the absolute state domain")
        error.diagnostics = {**record, "share": share, "ratio": ratio, "u": u}
        raise error
    bounded = min(float(length), max(0.0, share))
    return {**record, "share": bounded, "case": "rationalized",
            "domain_rounding_delta": bounded-share, "u": u, "price_ratio": q}


def row(profile, x, j, reserve, work):
    record = work.water(j, x)
    record.update(reserve_exact=str(reserve), lambda_value=None, branch=None,
                  domain="absolute state, not a [0,1] threshold clamp")
    base = [math.fsum((profile.initial[i], x[i])) for i in range(4)]
    net0 = [marginal(base[i], profile.alpha[i], profile.length[i], profile.late_targets[j][i])
            - profile.price[i] for i in range(4)]
    record["minimal_zero_carry_multiplier_observed"] = max(0.0, *net0)
    if reserve == 0:
        amounts, level = [0.0]*4, max(0.0, *net0)
        record["branch"] = "zero_carry"
    else:
        def demand(level):
            work.demand()
            query = {"lambda": level, "thresholds": [], "amounts": [], "complete": False}
            record["queries"].append(query)
            for i in range(4):
                work.threshold()
                item = threshold(profile.alpha[i], profile.length[i],
                                 profile.late_targets[j][i], profile.price[i]+level)
                query["thresholds"].append(item)
                query["amounts"].append(max(0.0, math.fsum((item["share"], -profile.initial[i], -x[i]))))
            mass = sum((Fraction(v) for v in query["amounts"]), Fraction())
            query.update(mass_exact=str(mass), dyadic_budget_feasible=mass <= reserve, complete=True)
            return list(query["amounts"]), mass

        zero_amounts, zero_mass = demand(0.0)
        if zero_mass <= reserve:
            amounts, level = zero_amounts, 0.0
            record["branch"] = "unbound"
        else:
            # One fixed conservative bracket: at this price every threshold uses
            # its no-service branch. No iterative expansion or narrow-box cap.
            high = max(2*(profile.alpha[i]/-math.expm1(-profile.alpha[i]*profile.length[i]))
                       * profile.late_targets[j][i] for i in range(4))
            if not math.isfinite(high) or high <= 0:
                raise ArithmeticError("nonpositive water-level upper endpoint")
            high_amounts, high_mass = demand(high)
            if high_mass != 0:
                raise ArithmeticError("fixed water-level upper endpoint did not empty demand")
            low = 0.0
            record["branch"] = "binding"
            record["stagnated_bracket"] = False
            for _ in range(WATER_STEPS):
                middle = low+(high-low)/2
                if not low < middle < high:
                    record["stagnated_bracket"] = True
                    break
                trial, mass = demand(middle)
                work.state["water_bisections"] += 1
                if mass > reserve:
                    low = middle
                else:
                    high, high_amounts, high_mass = middle, trial, mass
            amounts, level = high_amounts, high
            record["observed_bracket"] = [low, high]
    mass = sum((Fraction(v) for v in amounts), Fraction())
    if mass > reserve or min(amounts) < 0:
        raise ArithmeticError("selected late amounts are not dyadic feasible")
    final_marginal = [marginal(math.fsum((profile.initial[i], x[i], amounts[i])),
                              profile.alpha[i], profile.length[i], profile.late_targets[j][i])
                      - profile.price[i] for i in range(4)]
    gap = float(reserve)*max(0.0, *final_marginal)-math.fsum(v*g for v, g in zip(amounts, final_marginal))
    record.update(complete=True, lambda_value=level, amounts=amounts, slack_exact=str(reserve-mass),
                  net_marginals=final_marginal, simplex_gap_observed=gap,
                  lambda_slack_observed=level*float(reserve-mass),
                  coordinate_complementarity_observed=[amounts[i]*(level-final_marginal[i]) for i in range(4)],
                  formal_dual_gap_certificate=False)
    work.state["water_row_completions"] += 1
    work.state["current_water"] = None
    return record
