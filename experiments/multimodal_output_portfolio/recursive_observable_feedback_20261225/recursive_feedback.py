"""Finite belief/budget/preference Bellman reference using a non-entropic profile.

All arithmetic below uses Decimal at an explicitly chosen precision. This is an
independent mathematical example, not an HCSN numerical kernel or a continuous
FBSDE discretization. A target is sampled once; only real signal classes update
the belief. Utility parameters and their update rule are frozen externally.
"""
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache


def dec(value):
    if isinstance(value, Decimal):
        return value
    if isinstance(value, Fraction):
        return Decimal(value.numerator)/Decimal(value.denominator)
    return Decimal(str(value))


def power_mean(values, probabilities, exponent):
    """Positive utility values; exponent 0 is the exact geometric limit."""
    if (not values or len(values) != len(probabilities)
            or any(Fraction(p) < 0 for p in probabilities)
            or sum(Fraction(p) for p in probabilities) != 1):
        raise ValueError("a complete normalized visible-result law is required")
    values = tuple(dec(v) for v in values)
    if any(not v.is_finite() or v <= 0 for v in values):
        raise ValueError("strictly positive finite utility values required")
    exponent = dec(exponent)
    if not exponent.is_finite():
        raise ValueError("finite exponent required")
    if exponent == 0:
        return sum(dec(p)*v.ln() for p, v in zip(probabilities, values) if p).exp()
    moment = sum(dec(p)*(exponent*v.ln()).exp()
                 for p, v in zip(probabilities, values) if p)
    return (moment.ln()/exponent).exp()


def risk_mean(values, probabilities, gamma):
    gamma = dec(gamma)
    if not gamma.is_finite() or gamma <= 0:
        raise ValueError("positive risk aversion required")
    return power_mean(values, probabilities, 1-gamma)


def temporal_aggregate(consumption, continuation, psi, beta=Fraction(1, 2)):
    psi, beta = dec(psi), Fraction(beta)
    if not psi.is_finite() or psi <= 0 or not 0 < beta < 1:
        raise ValueError("positive EIS and strict temporal share required")
    return power_mean((consumption, continuation), (1-beta, beta), 1-1/psi)


def preference_parameters(preference):
    """P in [0,1], gamma(P)=1+P, psi=2, beta=1/2; immutable contract."""
    preference = Fraction(preference)
    if not 0 <= preference <= 1:
        raise ValueError("bounded preference state required")
    return 1+dec(preference), Decimal(2), Fraction(1, 2)


def likelihood(target, observation, accuracy):
    return accuracy if target == observation else 1-accuracy


def observation_branches(belief_one, accuracy):
    belief_one, accuracy = Fraction(belief_one), Fraction(accuracy)
    if not 0 <= belief_one <= 1 or not Fraction(1, 2) <= accuracy <= 1:
        raise ValueError("binary belief and registered signal channel required")
    prior = (1-belief_one, belief_one)
    result = []
    for observation in (0, 1):
        joint = tuple(prior[y]*likelihood(y, observation, accuracy) for y in (0, 1))
        mass = sum(joint)
        if mass:
            result.append((observation, mass, joint[1]/mass))
    return tuple(result)


def stop_value(belief_one, output, preference):
    if output not in (0, 1):
        raise ValueError("one of the two actual outputs is required")
    gamma, _, _ = preference_parameters(preference)
    rewards = tuple(9 if output == target else 1 for target in (0, 1))
    return risk_mean(rewards, (1-belief_one, belief_one), gamma)


def solve(prior_one, preference, budget, accuracy, endogenous=True):
    """Physical STOP costs one unit; QUERY costs one and reserves STOP's unit.

    QUERY's positive flow utility is fixed at .9; the .1 fee appears here once.
    Terminal utility is the fixed 9/1 outcome contract. Abstract physical units
    are reported separately. At most budget-1 signals can be acquired.
    """
    prior_one, preference, accuracy = map(Fraction, (prior_one, preference, accuracy))
    observation_branches(prior_one, accuracy)
    preference_parameters(preference)
    if type(budget) is not int or not 1 <= budget <= 3 or type(endogenous) is not bool:
        raise ValueError("this finite reference admits 1..3 integer budget units")

    @lru_cache(None)
    def bellman(belief, p, remaining):
        choices = [(stop_value(belief, d, p), ("stop", d)) for d in (0, 1)]
        if remaining >= 2:
            children, weights, plans = [], [], {}
            for observation, mass, posterior in observation_branches(belief, accuracy):
                next_p = (p+observation)/2 if endogenous else p
                child_value, child_plan = bellman(posterior, next_p, remaining-1)
                children.append(child_value)
                weights.append(mass)
                plans[observation] = child_plan
            gamma, psi, beta = preference_parameters(p)
            risk = risk_mean(children, weights, gamma)
            value = temporal_aggregate(Fraction(9, 10), risk, psi, beta)
            # Impossible result classes have no posterior or executed child.
            choices.append((value, ("query", plans.get(0), plans.get(1))))
        return max(choices, key=lambda pair: pair[0])

    value, plan = bellman(prior_one, preference, budget)
    return value, plan


def all_plans(budget):
    plans = [("stop", 0), ("stop", 1)]
    if budget >= 2:
        children = all_plans(budget-1)
        plans.extend(("query", left, right) for left in children for right in children)
    return tuple(plans)


def evaluate_plan_independently(plan, prior_one, preference, accuracy, endogenous=True):
    """Rebuild the hidden-target joint law from the whole visible history.

    It never calls the Bellman updater or observation_branches. Risk is aggregated
    at the declared observation stages, not flattened into terminal outcomes.
    """
    prior_one, preference, accuracy = map(Fraction, (prior_one, preference, accuracy))

    def at(subplan, history):
        masses = [1-prior_one, prior_one]
        for observation in history:
            for target in (0, 1):
                masses[target] *= accuracy if target == observation else 1-accuracy
        total = sum(masses)
        if not total:
            raise AssertionError("an impossible history was evaluated")
        posterior = tuple(mass/total for mass in masses)
        p = preference
        if endogenous:
            for observation in history:
                p = (p+observation)/2
        gamma, psi, beta = preference_parameters(p)
        if subplan[0] == "stop":
            return risk_mean(tuple(9 if subplan[1] == y else 1 for y in (0, 1)), posterior, gamma)
        values, weights = [], []
        for observation in (0, 1):
            mass = sum(masses[y]*(accuracy if y == observation else 1-accuracy)
                       for y in (0, 1))
            if mass:
                values.append(at(subplan[1+observation], history+(observation,)))
                weights.append(mass/total)
        return temporal_aggregate(Fraction(9, 10), risk_mean(values, weights, gamma), psi, beta)

    return at(plan, ())


def physical_statistics(plan, prior_one, accuracy):
    """Independent real outcome accuracy and physical work, not NDU surrogates."""
    prior_one, accuracy = Fraction(prior_one), Fraction(accuracy)
    total, correct, units = Fraction(0), Fraction(0), Fraction(0)
    def visit(subplan, target, probability, queries):
        nonlocal total, correct, units
        if subplan[0] == "stop":
            total += probability
            correct += probability*(subplan[1] == target)
            units += probability*(queries+1)
            return
        for observation in (0, 1):
            mass = probability*(accuracy if target == observation else 1-accuracy)
            if mass:
                visit(subplan[1+observation], target, mass, queries+1)
    for target, probability in enumerate((1-prior_one, prior_one)):
        if probability:
            visit(plan, target, probability, 0)
    if total != 1:
        raise AssertionError("the same hidden target must be counted exactly once")
    return {"outcome_correct_probability": str(correct), "mean_physical_units": str(units)}


def information_timing(gamma, psi):
    """Same c0=c1=1 and same terminal law {1,9}; reveal before/after time 1."""
    probabilities, outcomes = (Fraction(1, 2),)*2, (1, 9)
    early_inner = risk_mean(tuple(temporal_aggregate(1, y, psi) for y in outcomes),
                           probabilities, gamma)
    late_inner = temporal_aggregate(1, risk_mean(outcomes, probabilities, gamma), psi)
    return {"early_inner": early_inner, "late_inner": late_inner,
            "early_root": temporal_aggregate(1, early_inner, psi),
            "late_root": temporal_aggregate(1, late_inner, psi)}
