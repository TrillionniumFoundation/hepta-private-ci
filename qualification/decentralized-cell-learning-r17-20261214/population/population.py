"""Finite rational verification and prospective confidence-bound planning."""

import argparse
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

SUPPORT = (F(-1, 4), F(0), F(3, 4), F(1))
QGRID = tuple(F(i, 8) for i in range(9))
PROTOCOL_SHA = "d05dbd3406eabf0d42a05d1f482db0c48ab6bf527a8e441f1671c16c67bbc746"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compositions(total, slots):
    if slots == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for rest in compositions(total - first, slots - 1):
                yield (first,) + rest


def distributions(denominator):
    return [tuple(F(k, denominator) for k in counts) for counts in compositions(denominator, 4)]


def cdf(probabilities, value):
    return sum((p for x, p in zip(SUPPORT, probabilities) if x <= value), F(0))


def tail(probabilities, q):
    remaining, result = q, F(0)
    for value, mass in zip(SUPPORT, probabilities):
        used = min(remaining, mass)
        result += used * value
        remaining -= used
    require(remaining == 0, "quantile mass missing")
    return result


def envelope(probabilities, epsilon):
    previous, values = F(0), []
    for value in SUPPORT:
        upper = min(F(1), cdf(probabilities, value) + epsilon)
        values.append(upper - previous)
        previous = upper
    return tuple(values)


def shifted_tail(probabilities, q, epsilon):
    return SUPPORT[0] * min(q, epsilon) + tail(probabilities, max(F(0), q - epsilon))


def finite_checks():
    empirical, populations = distributions(4), distributions(8)
    pop_cdf = [tuple(cdf(p, x) for x in SUPPORT) for p in populations]
    pop_tail = [[tail(p, q) for q in QGRID] for p in populations]
    counts = {"cdf_tail_equalities": 0, "cdf_population_minima": 0,
              "rectangular_minima": 0, "gain_minima": 0, "q_monotonicity": 0}
    for p, values in zip(populations, pop_tail):
        for rho in (F(0), F(1, 16)):
            objectives = [1 - q + value - rho * q for q, value in zip(QGRID, values)]
            for left, right in zip(objectives, objectives[1:]):
                require(left >= right, "absolute utility is not decreasing in q")
                counts["q_monotonicity"] += 1
    for p in empirical:
        cdf_p = tuple(cdf(p, x) for x in SUPPORT)
        for epsilon in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
            upper = envelope(p, epsilon)
            require(upper in populations, "endpoint absent from independent grid")
            eligible = [i for i, f in enumerate(pop_cdf)
                        if all(abs(a - b) <= epsilon for a, b in zip(f, cdf_p))]
            minima = [min(pop_tail[i][j] for i in eligible) for j in range(len(QGRID))]
            for j, q in enumerate(QGRID):
                value = shifted_tail(p, q, epsilon)
                require(value == tail(upper, q), "shifted quantile integral")
                require(value == minima[j], "CDF-envelope grid minimum")
                counts["cdf_tail_equalities"] += 1
                counts["cdf_population_minima"] += 1
            for rho in (F(0), F(1, 16)):
                for gate in (F(0), F(1, 64)):
                    for right, q_upper in enumerate(QGRID):
                        for cost_upper in (F(0), F(1, 8), F(1, 4)):
                            costs = [c for c in (F(0), F(1, 8), F(1, 4)) if c <= cost_upper]
                            enumerated = min(1 - q - c + minima[j] - rho * q - gate
                                             for j, q in enumerate(QGRID[:right + 1]) for c in costs)
                            predicted = 1 - q_upper - cost_upper + tail(upper, q_upper) - rho * q_upper - gate
                            require(predicted == enumerated, "rectangular minimum")
                            counts["rectangular_minima"] += 1
                        for left, q_lower in enumerate(QGRID[:right + 1]):
                            q_star = min(q_upper, max(q_lower, cdf(upper, rho)))
                            predicted = tail(upper, q_star) - rho * q_star - gate
                            enumerated = min(minima[j] - rho * QGRID[j] - gate for j in range(left, right + 1))
                            require(predicted == enumerated, "convex gain minimum")
                            counts["gain_minima"] += 1
    counter = (F(1, 2), F(0), F(0), F(1, 2))
    require(tail(counter, F(1, 2)) == -F(1, 8), "gain counterexample minimum")
    require(tail(counter, F(1)) == F(3, 8), "gain counterexample upper endpoint")
    return {"empirical_distributions": len(empirical), "population_grid_distributions": len(populations),
            "counts": counts, "gain_nonmonotonicity": {"q_star": "1/2", "minimum": "-1/8", "at_q_upper_1": "3/8"}}


def planning():
    # Decimal values here are planning displays. Rational enumeration above is exact.
    with localcontext() as ctx:
        ctx.prec = 70
        delta, cmax = D("0.05"), D("0.25")
        n = D(4)
        r = ((D(3) / delta).ln() / (2 * n)).sqrt()
        eps = ((D(6) / delta).ln() / (2 * n)).sqrt()
        q_upper, cost_upper = min(D(1), r), min(cmax, cmax * r)
        optimistic_tail = -cmax * min(q_upper, eps) + max(D(0), q_upper - eps)
        best_absolute = 1 - q_upper - cost_upper + optimistic_tail
        generic = []
        for family in (1, 4):
            log_a = (D(3 * family) / delta).ln()
            log_b = (D(6 * family) / delta).ln()
            coefficient = (1 + 2 * cmax) * log_a.sqrt() + (1 + cmax) * log_b.sqrt()
            for margin in (D("0.02"), D("0.05"), D("0.10")):
                cutoff = coefficient * coefficient / (2 * margin * margin)
                # One extra integer beyond floor+1 avoids numerical boundary ambiguity.
                planned = int(cutoff) + 2
                radius = coefficient / (2 * D(planned)).sqrt()
                require(radius < margin, "planned margin bound")
                generic.append({"allocation_family": family, "declared_margin": str(margin),
                                "strict_real_cutoff": str(cutoff), "planned_n_each": planned,
                                "bound_at_planned_n": str(radius)})
        gain = []
        log_gain = (D(4) / delta).ln()
        for failure_fraction in (D(1), D("0.5"), D("0.25"), D("0.1")):
            cutoff = (2 + cmax) ** 2 * log_gain / (2 * failure_fraction ** 2)
            first_integer = int(cutoff) + 1
            require(min(cutoff - int(cutoff), first_integer - cutoff) > D("1e-40"),
                    "planning result too close to an integer for displayed precision")
            radius = (log_gain / (2 * D(first_integer))).sqrt()
            bound = failure_fraction - (2 + cmax) * radius
            require(bound > 0, "optimistic gain planning")
            gain.append({"declared_empirical_failure_floor": str(failure_fraction),
                         "strict_real_cutoff": str(cutoff), "first_integer_n_each": first_integer,
                         "optimistic_gain_at_n": str(bound)})
        four_r = (log_gain / D(8)).sqrt()
        q_lower = max(D(0), 1 - four_r)
        q_star = min(D(1), max(q_lower, four_r))
        gain_at_four = -cmax * min(q_star, four_r) + max(D(0), q_star - four_r)
        return {"delta": str(delta), "cmax": str(cmax),
                "four_trial_optimistic_absolute": {"q_upper": str(q_upper), "cost_upper": str(cost_upper),
                    "cdf_radius": str(eps), "lower_bound": str(best_absolute)},
                "four_trial_optimistic_same_a_gain": {"two_sided_radius": str(four_r),
                    "q_lower": str(q_lower), "worst_q": str(q_star), "lower_bound": str(gain_at_four)},
                "generic_margin_planning": generic, "optimistic_gain_thresholds": gain}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = Path(__file__).with_name("PROTOCOL.md")
    require(hashlib.sha256(protocol.read_bytes()).hexdigest() == PROTOCOL_SHA, "protocol changed")
    result = {"protocol_sha256": PROTOCOL_SHA, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope": "New mathematical verification only; no old task panel and no new empirical user data.",
              "finite_verification": finite_checks(), "prospective_planning": planning(), "passed": True}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": True, "finite_verification": result["finite_verification"],
                      "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
