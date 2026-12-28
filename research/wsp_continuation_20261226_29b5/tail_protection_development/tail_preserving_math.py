"""Exact finite-distribution helpers for a terminal-only upper-tail guard.

This module has no model, oracle, sampling, optimization, or deployment API.
Theorems concern one fixed population law, not a collection of per-world VaRs.
"""
from fractions import Fraction as F
import math


def distribution(rows):
    out = {}
    for loss, mass in rows:
        loss, mass = F(loss), F(mass)
        if mass < 0:
            raise ValueError("negative mass")
        if mass:
            out[loss] = out.get(loss, F()) + mass
    if not out or sum(out.values(), F()) != 1:
        raise ValueError("distribution must have unit mass")
    return out


def hinge(pmf, threshold, tau=F(1, 20)):
    threshold, tau = F(threshold), F(tau)
    if not 0 < tau < 1:
        raise ValueError("tail fraction")
    return threshold + sum((m * max(x-threshold, F())
                            for x, m in pmf.items()), F()) / tau


def cvar(pmf, tau=F(1, 20)):
    """Top-tail integral, splitting an atom when the tail ends inside it."""
    tau = F(tau)
    if not 0 < tau < 1 or sum(pmf.values(), F()) != 1:
        raise ValueError("tail fraction or mass")
    remaining, total = tau, F()
    for loss, mass in sorted(pmf.items(), reverse=True):
        used = min(remaining, mass)
        total += loss * used
        remaining -= used
        if not remaining:
            return total / tau
    raise AssertionError("incomplete tail")


def tail_mass(pmf, threshold, *, strict=False):
    threshold = F(threshold)
    return sum((m for x, m in pmf.items()
                if x > threshold or not strict and x == threshold), F())


def minimizers_at_atoms(pmf, tau=F(1, 20)):
    tau = F(tau)
    return [t for t in sorted(pmf)
            if tail_mass(pmf, t, strict=True) <= tau <= tail_mass(pmf, t)]


def mixture(weighted_distributions):
    rows = []
    total = F()
    for weight, pmf in weighted_distributions:
        weight = F(weight)
        if weight < 0:
            raise ValueError("negative mixture weight")
        total += weight
        rows.extend((x, weight*m) for x, m in pmf.items())
    if total != 1:
        raise ValueError("mixture weights")
    return distribution(rows)


def unchanged_above(parent, candidate, eta):
    """Stronger than equality of an arbitrarily finite list of hinge values."""
    eta = F(eta)
    return ({x:m for x,m in parent.items() if x > eta}
            == {x:m for x,m in candidate.items() if x > eta})


def audit_tail_guard(parent, candidate, eta, tau=F(1, 20)):
    """Audit finite PMFs. This is not a population inference procedure."""
    eta, tau = F(eta), F(tau)
    same = unchanged_above(parent, candidate, eta)
    weak = tail_mass(parent, eta) >= tau
    strong = tail_mass(parent, eta, strict=True) >= tau
    before, after = cvar(parent, tau), cvar(candidate, tau)
    return dict(same_strict_upper_tail=same, weak_tail_premise=weak,
                strong_tail_premise=strong,
                risk_nonincrease_implied=same and weak,
                risk_equality_implied=same and strong,
                risk_before=str(before), risk_after=str(after),
                observed_nonincrease=after <= before,
                observed_equality=after == before)


def guarded_side(parent_action, proposed_side, fee_upper, fee_cap):
    """Only a legal SUBMIT side can change; no law/posterior is an input.

    Fee bound validity is a caller obligation. Invalid local numeric inputs
    must be handled as parent fallback by a verified outer adapter.
    """
    if type(parent_action) is not int or parent_action not in range(6):
        raise ValueError("parent action")
    if parent_action not in (4, 5):
        return parent_action
    if type(proposed_side) is not int or proposed_side not in (4, 5):
        raise ValueError("terminal side")
    if type(fee_upper) not in (int, F) or type(fee_cap) not in (int, F):
        raise ValueError("exact fee bounds required")
    fee_upper, fee_cap = F(fee_upper), F(fee_cap)
    if fee_upper < 0 or fee_cap < 0:
        raise ValueError("nonnegative fees")
    return proposed_side if fee_upper <= fee_cap else parent_action


def conservative_history_fee_upper(charges, tick):
    """Bound sum(F(float(child.charges-parent.charges))).

    Requires binary64 round-to-nearest subtraction, every recorded charge in
    [0,2], initial charge zero, and exactly tick increments, tick <= 6.
    This function checks the current word only; history/FENV assumptions need
    separate validation. It does not assert F(charges) is the exact fee.
    """
    if type(charges) is not float or not math.isfinite(charges) or not 0 <= charges <= 2:
        raise ValueError("charge word")
    if type(tick) is not int or not 0 <= tick <= 6:
        raise ValueError("tick")
    return F(charges) + tick * F(1, 1 << 52)


def exp_lower(integer, terms=64):
    if type(integer) is not int or integer < 0 or type(terms) is not int or terms < 0:
        raise ValueError("nonnegative integer arguments")
    term = total = F(1)
    for k in range(1, terms+1):
        term *= F(integer, k)
        total += term
    return total


def planned_family():
    """Four fixed terminal proposals, two laws, two cohorts, vs E6 only."""
    coordinates = 4*2*2 + 2*2
    log_upper, nominal_alpha = 11, F(1, 1000)
    actual_error_upper = F(2*coordinates) / exp_lower(log_upper)
    assert actual_error_upper <= nominal_alpha
    previous = (F(2*9090)/exp_lower(14, 24)
                + F(2*(15150+21210))/exp_lower(15, 24)
                + F(1, 100) + F(2*109080)/exp_lower(20, 64))
    assert previous + nominal_alpha < F(1, 20)
    return dict(coordinates=coordinates, log_upper=log_upper,
                nominal_alpha=str(nominal_alpha),
                exact_family_error_upper=str(actual_error_upper),
                previous_registered_error_upper=str(previous),
                planned_total_using_nominal=str(previous+nominal_alpha),
                planned_total_using_exact_bound=str(previous+actual_error_upper),
                mean_range=[-2, 2], tail_mass_range=[0, 1],
                pooled_bounds_derived_from_two_cohorts=True,
                new_samples_or_alpha_spent=False)
