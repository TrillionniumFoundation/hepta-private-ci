"""Predeclared exact finite fixture. It is not a neural/semantic benchmark."""
from dataclasses import replace
from fractions import Fraction as Q
from itertools import product
from finite_joint_kernel import Kernel, State
from finite_backup import Profile, Work, plan

CASE_IDS = ("direct_stop", "two_tick_joint_feedback")
PRECISION = 32
GRID_DENOMINATOR = 1

def make_case(name):
    if name not in CASE_IDS:
        raise ValueError("undeclared case")
    horizon = 0 if name == "direct_stop" else 2
    bits = tuple(product((0, 1), repeat=4))
    kernel = Kernel(
        maxima=(1, 1, 1, 1), budget_cap=2, horizon=horizon,
        weights=((Q(1, 3), Q(2, 3)),),
        base=(((Q(1, 8), Q(1, 6), Q(1, 10), Q(1, 12)),
               (Q(1, 6), Q(1, 8), Q(1, 12), Q(1, 10))),),
        rate=(((Q(1, 3), Q(1, 4), Q(1, 5), Q(1, 6)),
               (Q(1, 4), Q(1, 3), Q(1, 6), Q(1, 5))),),
        charge=tuple(tuple(1 for _ in bits) for _ in range(2)),
        fee=tuple(tuple(Q(1+h+sum((i+1)*bit for i, bit in enumerate(b)), 128)
                        for b in bits) for h in range(2)),
        fee_rate=tuple(tuple(tuple(Q(1+(i+h) % 3, 256) for i in range(4))
                             for _ in bits) for h in range(2)))
    kernel.validate()
    profile = Profile(beta=Q(1, 4), delta=Q(1), rho=Q(1), lam=Q(1, 4),
                      gamma=Q(1), reward=-Q(1, 64), box=Q(1))
    stops = {s: -Q(sum(1-v for v in s.progress), 4) for s in kernel.states()}
    initial = ((State(0, (0, 0, 0, 0), 2, horizon), Q(1)),)
    return kernel, stops, profile, initial

def rejections(emit):
    """Four fixed interface negatives, all before risk/H evaluation."""
    kernel, stops, profile, initial = make_case("two_tick_joint_feedback")
    wrong_weights = replace(kernel, weights=((Q(1), Q(1)),))
    wrong_charge = replace(kernel, charge=((Q(1, 2), *kernel.charge[0][1:]),
                                          kernel.charge[1]))
    wrong_profile = replace(profile, gamma=Q(7, 4))
    missing = dict(stops)
    missing.pop(next(iter(missing)))
    missing_work = Work()
    trials = (
        ("non_normalized_latent", lambda: wrong_weights.validate()),
        ("non_integer_physical_budget", lambda: wrong_charge.validate()),
        ("no_contraction_common_box", lambda: wrong_profile.validate(kernel, stops)),
        ("missing_stop_state", lambda: plan(kernel, missing, profile,
            GRID_DENOMINATOR, PRECISION, initial, emit, missing_work)))
    outcomes = []
    for name, operation in trials:
        try:
            operation()
        except ValueError as error:
            row = {"type": "REJECTION", "name": name,
                   "observed_exception": type(error).__name__, "message": str(error)}
            emit(row)
            outcomes.append(row)
        else:
            raise AssertionError("declared invalid input accepted: "+name)
    if missing_work.risk_started or missing_work.h.inverse_started:
        raise AssertionError("invalid missing-STOP input entered science")
    return outcomes
