"""Independent 70-digit whole-path moments; never imports the Bellman backend."""
from fractions import Fraction
import mpmath as mp


def exact(value):
    if isinstance(value, Fraction):
        return mp.mpf(value.numerator) / value.denominator
    if isinstance(value, float):
        numerator, denominator = value.as_integer_ratio()
        return mp.mpf(numerator) / denominator
    return mp.mpf(value)


def routes(tree, policy):
    root, left, right = policy
    for first in tree["root"][root]:
        if first.child is None:
            yield (first,)
        else:
            choice = left if first.child.endswith("0") else right
            for last in tree["children"][first.child][1][choice]:
                yield (first, last)


def moment_value(weighted_returns, eta):
    if eta == 0:
        mean = mp.fsum(p*r for p, r in weighted_returns)
        return mean, mean
    moment = mp.fsum(p*mp.exp(-eta*r) for p, r in weighted_returns)
    return (1-moment)/eta, -mp.log(moment)/eta


def evaluate(spec, tree, policy):
    with mp.workdps(70):
        eta, rate, lower = map(exact, (spec["eta"], spec["rate"], spec["lower"]))
        initial = spec["budget"]
        potential = rate*exact(initial)+lower
        original, shifted, reported = [], [], []
        probability_sum, maximum_identity = Fraction(0), mp.mpf(0)
        minimum_shifted, maximum_shifted = mp.inf, -mp.inf
        for path_number, route in enumerate(routes(tree, policy)):
            budget, probability, paid = initial, Fraction(1), Fraction(0)
            discount, raw, changed = mp.mpf(1), mp.mpf(0), mp.mpf(0)
            for edge in route:
                if not (0 <= edge.cost <= budget and
                        0 <= edge.next_budget <= budget-edge.cost and
                        0 <= edge.probability <= 1):
                    raise ValueError("Independent path is physically inadmissible")
                if not (-spec["rate"]*edge.cost <=
                        Fraction.from_float(edge.reward) <= 0):
                    raise ValueError("Independent reward support failure")
                r, d = exact(edge.reward), exact(edge.discount)
                if not 0 <= d <= 1:
                    raise ValueError("Independent discount support failure")
                p_before = rate*exact(budget)+lower
                p_after = rate*exact(edge.next_budget)+lower
                raw += discount*r
                changed += discount*(r+p_before-d*p_after)
                discount *= d
                probability *= edge.probability
                paid += edge.cost
                budget = edge.next_budget
            quality = exact(route[-1].quality)
            if not -lower <= quality <= 1:
                raise ValueError("Independent terminal support failure")
            raw += discount*quality
            changed += discount*(quality+rate*exact(budget)+lower)
            mass = exact(probability)
            original.append((mass, raw))
            shifted.append((mass, changed))
            probability_sum += probability
            maximum_identity = max(maximum_identity, abs(changed-raw-potential))
            minimum_shifted, maximum_shifted = min(minimum_shifted, changed), max(maximum_shifted, changed)
            reported.append({"path": path_number,
                             "probability": [probability.numerator, probability.denominator],
                             "paid": [paid.numerator, paid.denominator],
                             "final_budget": [budget.numerator, budget.denominator],
                             "original_return": str(raw), "shifted_return": str(changed),
                             "total_discount": str(discount)})
        if probability_sum != 1:
            raise ValueError("Independent full-path mass is not one")
        u, ce = moment_value(original, eta)
        v, shifted_ce = moment_value(shifted, eta)
        return {"u": u, "shifted_u": v, "ce": ce, "shifted_ce": shifted_ce,
                "potential": potential, "identity_error": maximum_identity,
                "minimum_shifted": minimum_shifted, "maximum_shifted": maximum_shifted,
                "paths": reported}
