"""The predeclared 36-case score grid, using exact Fraction arithmetic only."""
from fractions import Fraction as Q

from common import PLAN, require


def rational(value):
    value = Q(value)
    return [value.numerator, value.denominator]


def pair(values):
    return [rational(x) for x in values]


def choose(selector, y1, y2, p, q):
    if selector == "fixed1":
        return 1
    if selector == "fixed2":
        return 2
    require(selector == "sampled_confidence", "Fixed selector names")
    confidence1 = p if y1 else 1 - p
    confidence2 = q if y2 else 1 - q
    require(confidence1 != confidence2, "No ties on the fixed open ordering region")
    return 1 if confidence1 > confidence2 else 2


def one_case(case_id, p, q, fee_name, fee, selector):
    require(0 < p < 1 and max(p, 1 - p) < q < 1, "Declared ordering region")
    atoms, probability_sum, quality_sum, objective_sum = [], Q(0), Q(0), Q(0)
    full, direct, selected, score_mean = ([Q(0), Q(0)] for _ in range(4))
    for y1 in (0, 1):
        for y2 in (0, 1):
            r1, r2 = (p if y1 else 1 - p), (q if y2 else 1 - q)
            mass = r1 * r2
            score = (Q(1 if y1 else -1) / r1, Q(1 if y2 else -1) / r2)
            mass_derivative = ((1 if y1 else -1) * r2, r1 * (1 if y2 else -1))
            index = choose(selector, y1, y2, p, q)
            delivered = y1 if index == 1 else y2
            objective = Q(delivered) - fee
            contribution = tuple(mass * objective * item for item in score)
            direct_contribution = tuple(objective * item for item in mass_derivative)
            retained = tuple(contribution[k] if index == k + 1 else Q(0) for k in range(2))
            require(contribution == direct_contribution, "Atom score equals direct probability derivative")
            if selector == "sampled_confidence":
                require(index == (2 if y2 else 1), "Exact sampled-confidence selection law")
            probability_sum += mass
            quality_sum += mass * delivered
            objective_sum += mass * objective
            for k in range(2):
                full[k] += contribution[k]
                direct[k] += direct_contribution[k]
                selected[k] += retained[k]
                score_mean[k] += mass * score[k]
            atoms.append(dict(y1=y1, y2=y2, selected_index=index, delivered=delivered,
                proposal_mass=pair((r1, r2)), joint_mass=rational(mass),
                sampled_confidence=pair((r1, r2)), reward=rational(objective),
                joint_log_score=pair(score), joint_probability_derivative=pair(mass_derivative),
                full_score_contribution=pair(contribution), direct_contribution=pair(direct_contribution),
                selected_only_contribution=pair(retained)))
    if selector == "sampled_confidence":
        quality, gradient, wrong = p + q - p * q, (1 - q, 1 - p), (1 - q, 1 - fee)
    elif selector == "fixed1":
        quality, gradient, wrong = p, (Q(1), Q(0)), (Q(1), Q(0))
    else:
        quality, gradient, wrong = q, (Q(0), Q(1)), (Q(0), Q(1))
    bias = tuple(selected[k] - full[k] for k in range(2))
    expected_bias = (Q(0), p - fee) if selector == "sampled_confidence" else (Q(0), Q(0))
    require(probability_sum == 1 and score_mean == [0, 0], "Normalized law and zero-mean full score")
    require(quality_sum == quality and objective_sum == quality - fee, "Exact expectation and fixed fee")
    require(tuple(full) == tuple(direct) == gradient, "Full joint score is the analytic derivative")
    require(tuple(selected) == wrong and bias == expected_bias, "Retained-score gradient and its exact bias")
    return dict(case_id=case_id, p=rational(p), q=rational(q), fee=rational(fee),
        fee_name=fee_name, fee_derivative_is_zero=True, selector=selector,
        atom_count=len(atoms), atoms=atoms, probability_sum=rational(probability_sum),
        expected_quality=rational(quality_sum), expected_net_reward=rational(objective_sum),
        analytic_gradient=pair(gradient), full_score_gradient=pair(full),
        direct_probability_gradient=pair(direct), retained_score_gradient=pair(selected),
        retained_minus_true=pair(bias), zero_bias=bias == (0, 0),
        ordering_region="0<p<1 and max(p,1-p)<q<1; fee is held fixed")


def run(record_case):
    counts = dict(cases=0, atoms=0, sampled_biased_cases=0,
        sampled_accidental_zero_bias=0, fixed_selector_unbiased_cases=0)
    for p in (Q(2, 5), Q(3, 5)):
        for q in (Q(3, 4), Q(7, 8)):
            for fee_name, fee in (("zero", Q(0)), ("one_tenth", Q(1, 10)), ("numeric_p", p)):
                for selector in ("sampled_confidence", "fixed1", "fixed2"):
                    value = one_case(counts["cases"], p, q, fee_name, fee, selector)
                    record_case(value)  # Persist each complete case before moving to the next.
                    counts["cases"] += 1
                    counts["atoms"] += value["atom_count"]
                    if selector == "sampled_confidence":
                        key = "sampled_accidental_zero_bias" if value["zero_bias"] else "sampled_biased_cases"
                        counts[key] += 1
                    else:
                        require(value["zero_bias"], "Fixed proposal choice is unbiased")
                        counts["fixed_selector_unbiased_cases"] += 1
    require(counts == dict(cases=PLAN["fraction_cases"], atoms=PLAN["fraction_atoms"],
        sampled_biased_cases=8, sampled_accidental_zero_bias=4, fixed_selector_unbiased_cases=24),
        "The finite grid has its exact declared size and bias categories")
    return counts
