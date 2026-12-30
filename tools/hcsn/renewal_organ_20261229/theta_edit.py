"""CPU F64 research check for bounded theta histories and protected typed heads.

Run from hepta-private-ci with PYTHONPATH=. This has no live action consumer.
The labels encode an explicit mathematical specification, not user judgments.
"""
import json
import math
import numpy as np
from scipy.special import erfcx, log_softmax
from scipy.optimize import brentq

from tools.hcsn.theta_memory_20261229.memory import from_tolerance
from tools.parameter_field import mergeable_readout as qr
from tools.parameter_field.observable_readout import (
    ObservationMismatchError, solve_observable_readout,
)

EPS = 1e-5
ROLES = np.array([[1., 1., 0.], [1., 0., 1.], [1., -1., -1.]])
# The three labels are defer, review and propose. No live execution.
LIMITS = np.array([[0.30, 0.65], [0.12, 0.44], [0.58, 0.90]])
NAMES = ("reference", "sensitive_to_weak_signal", "requires_strong_signal")


def check(pred, detail):
    if not pred:
        raise ArithmeticError(detail)


def bounded_input_error(eps, n_modes):
    """Real-arithmetic bound for from_tolerance's log grid and [0,1] drive."""
    a = math.pi / 6
    h = 2 * math.pi * a / math.log1p(8 / (math.cos(a) * eps))
    n = (n_modes - 1) // 2
    check(2*n + 1 == n_modes, "unexpected grid")
    strip = 2 / (math.cos(a) * math.cos(2*a) * math.expm1(2*math.pi*a/h))
    tail = (4*h/math.pi) * math.exp(-(n+1)*h) / -math.expm1(-h)
    check(strip + tail <= 0.751 * eps, "wrong log grid")
    return strip + tail


def features(role, m):
    """Role x affine readout coordinates [r0,r0*m,r1,r1*m,r2,r2*m]."""
    return np.kron(ROLES[role:role+1], np.column_stack((np.ones_like(m), m)))


def oracle_scores(role, m):
    lo, hi = LIMITS[role]
    return 4 * np.column_stack((lo-m, np.zeros_like(m), m-hi))


def center(a):
    return a - a.mean(axis=1, keepdims=True)


def compile_role(w, role):
    """Change only the active role while preserving every other affine map."""
    anchors = np.array([0., 0.25, 0.75, 1.])
    k = np.vstack([features(r, np.array([0., 1.])) for r in range(3) if r != role])
    _, singular, vt = np.linalg.svd(k, full_matrices=True)
    check(singular[-1] > 0.1, "rank loss in protected span")
    q = vt[len(singular):].T
    h = features(role, anchors)
    a = h @ q
    base = center(h @ w)
    target = center(oracle_scores(role, anchors))
    d = target - base
    # Artificial normalized edit observations are specified by the author.
    # They do not represent probabilities obtained by querying another model.
    solved = solve_observable_readout(a, log_softmax(d, axis=1))
    ident = "role=%d|theta-grid-v1|slope=4|defer-review-propose" % role
    left = qr.leaf(a[:2], d[:2], [0, 1], ident)
    right = qr.leaf(a[2:], d[2:], [2, 3], ident)
    merged = qr.merge(left, right)
    field, info = qr.recover(merged)
    check(info["rank"] == 2 and info["condition_number"] < 10, "ill conditioned")
    diff = float(np.max(abs(field-solved.field)))
    candidate = w + q @ field.T
    drift = float(np.max(abs(k @ candidate-k @ w)))
    actual = float(np.max(abs(center(h @ candidate)-target)))
    norm = float(np.linalg.norm(candidate-w))
    check(np.isfinite(candidate).all() and norm <= 10 and max(drift, actual, diff)<1e-12,
          "materialized candidate failed")
    # A contradictory edit must fail the strict path. The merged residual
    # must also expose that the extra row cannot be satisfied.
    bad = d[:1] + np.array([[1., 0., -1.]])
    bad_summary = qr.merge(merged, qr.leaf(a[:1], bad, [4], ident))
    _, bad_info = qr.recover(bad_summary)
    check(bad_info["squared_objective"] > 0.1, "contradiction disappeared")
    try:
        solve_observable_readout(np.vstack((a, a[:1])), log_softmax(np.vstack((d, bad)), axis=1))
    except ObservationMismatchError:
        pass
    else:
        raise ArithmeticError("contradictory observations accepted")
    return candidate, dict(role=NAMES[role], retained_rank=len(singular), editable_rank=info["rank"],
        max_protected_drift=drift, max_target_error=actual, qr_svd_max_difference=diff,
        update_norm=norm, contradictory_objective=bad_info["squared_objective"],
        strict_contradiction_rejected=True)


def histories(memory, count, seed):
    """Independent audit of event ordering and integration, with zero prehistory."""
    rng = np.random.default_rng(seed)
    half = brentq(lambda t: erfcx(np.sqrt(t)) - 0.5, 0., 5.)
    lam = math.log(2.) / half
    data = []
    for i in range(count):
        n = int(rng.integers(3, 32))
        dt = 10**rng.uniform(-4, 0.5, n)
        speed = 10**rng.uniform(-1, 1, n)
        u = rng.uniform(size=n) if i % 2 else rng.integers(0, 2, n).astype(float)
        elapsed = dt * speed
        # Exact output via step responses of the continuous reference law.
        ages = np.r_[0., np.cumsum(elapsed[::-1])]
        exact = -np.diff(erfcx(np.sqrt(ages))) @ u[::-1]
        single = -np.diff(np.exp(-lam*ages)) @ u[::-1]
        state = memory.initial()
        for delta, value in zip(elapsed, u):
            state = memory.lowpass_step(state, delta, value=value)
        data.append([exact, memory.output(state), single, u[-1]])
    return np.array(data).T


def boundary_panel(memory, w, bound):
    """Deliberately straddle the exact and approximate step-response roots.

    This is a generated stress panel. Replaying into a finer memory requires
    stored history or an independently maintained fine state.
    """
    tighter = from_tolerance(1e-9)
    fine_bound = bounded_input_error(1e-9, tighter.size)
    trials = []
    for r, pair in enumerate(LIMITS):
        for threshold in pair:
            t0 = brentq(lambda t: 1-erfcx(np.sqrt(t))-threshold, 1e-8, 1e3)
            t1 = brentq(lambda t: 1-memory.kernel(t)-threshold, 1e-8, 1e3)
            dt = (t0+t1)/2
            truth = int(oracle_scores(r, np.array([1-erfcx(np.sqrt(dt))])).argmax())
            def decision(bank, limit):
                m = bank.output(bank.lowpass_step(bank.initial(), dt, value=1.))
                scores = (features(r, np.array([m])) @ w)[0]
                ordered = np.sort(scores)
                safe = bool(ordered[-1] - ordered[-2] > 8*limit + 1e-11)
                return int(scores.argmax()), safe
            coarse, accepted = decision(memory, bound)
            fine, accepted_fine = decision(tighter, fine_bound)
            check(coarse != truth and not accepted, "coarse decision should abstain")
            check(fine == truth and accepted_fine, "fine replay failed")
            trials.append(dict(role=NAMES[r], threshold=threshold, duration=dt,
                          exact=truth, coarse=coarse, coarse_accepted=accepted,
                          fine_replay=fine, fine_accepted=accepted_fine))
    return dict(fine_modes=tighter.size, fine_bound=fine_bound, cases=trials)


def qualify():
    memory = from_tolerance(EPS)
    bound = bounded_input_error(EPS, memory.size)
    # Parent shares one affine decision rule across all three roles.
    w = np.zeros((6, 3))
    w[0] = np.array([4 * LIMITS[0, 0], 0., -4 * LIMITS[0, 1]])
    w[1] = np.array([-4., 0., 4.])
    stages, edit_checks = [w], []
    for r in [1, 2]:
        w, info = compile_role(w, r)
        stages.append(w)
        edit_checks.append(info)

    # No history samples enter weight construction or threshold selection.
    exact, m, single, latest = histories(memory, count=2048, seed=87651)
    err = float(np.max(abs(m - exact)))
    check(err < bound, "reference outside real-arithmetic budget on test")
    rows = []
    for r, name in enumerate(NAMES):
        y = oracle_scores(r, exact).argmax(axis=1)
        errors = [int(np.count_nonzero((features(r, m) @ s).argmax(axis=1) != y))
                  for s in stages]
        scores = features(r, m) @ w
        ordered = np.sort(scores, axis=1)
        # Max pairwise slope is eight. A tiny numerical allowance is used
        # here for the sampled F64 panel only, not as an IEEE interval proof.
        cert = (ordered[:, -1] - ordered[:, -2]) > 8 * bound + 1e-11
        wrong = scores.argmax(axis=1) != y
        check(not np.any(cert & wrong), "incorrect high-margin output")
        rows.append(dict(role=name, stage_errors=errors, certified_margin_count=int(cert.sum()),
             wrong_at_certified_margin=int((cert & wrong).sum()),
             single_mode_errors=int(np.count_nonzero((features(r, single) @ w).argmax(axis=1) != y)),
             latest_errors=int(np.count_nonzero((features(r, latest) @ w).argmax(axis=1) != y))))
    # Same physical signal and duration, different clocks. Dropping the
    # clock aliases scenarios with incompatible prescribed decisions.
    pair = 1-erfcx(np.sqrt(np.array([0.01, 10.])))
    incompatible = oracle_scores(0, pair).argmax(axis=1).tolist()
    check(incompatible == [0, 2], "clock should matter")
    return dict(profile="analytic typed policy, CPU F64, no BP, no deployment", epsilon=EPS,
        modes=memory.size, uniform_real_bound_01=bound, test_samples_per_role=len(exact),
        max_abs_filter_error=err, edits=edit_checks, rows=rows, clock_alias_decisions=incompatible,
        boundary_stress=boundary_panel(memory, w, bound), final_weights=w.tolist(),
        aggregating_roles_as_independent_samples=False)


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, allow_nan=False))
