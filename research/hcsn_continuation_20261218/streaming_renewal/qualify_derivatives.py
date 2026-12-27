"""Finite differences and state-chain ablations; no Torch derivative oracle."""

import numpy as np

from .adjoint import vjp
from .qualification_common import PHYSICAL, PROTOCOL, cotangents, fd_pass, fixture, objective, pack_gradient
from .state import StreamModel, begin, checkpoint, make_state, restore
from .transition import advance
from aggregate_renewal.forward import AggregateProfile, evaluate
from aggregate_renewal.manual import vjp as parent_vjp


def chained(model, boundary, cuts, upstream, terminal, omit=None):
    state, tapes, cursor = begin(model, boundary[0]), [], 0
    for end in cuts:
        result = advance(model, state, boundary[cursor + 1:end + 1], record=True)
        tapes.append((cursor, end, result.tape))
        state = restore(model, checkpoint(model, result.state))
        cursor = end
    bars = dict(terminal)
    full = np.zeros(len(boundary) + 4)
    for cursor, end, tape in reversed(tapes):
        if omit and end != cuts[-1]:
            bars[omit] = np.zeros_like(bars[omit])
        grad = vjp(tape, upstream[cursor:end], bars)
        full[cursor + 1:end + 1] = grad["boundary"]
        full[-4:] += [grad["physical"][name] for name in PHYSICAL]
        bars = grad["state"]
    full[0] = bars["boundary"]
    return full


def run(record):
    for case in PROTOCOL["cases"]:
        model, b = fixture(case)
        n, p = case["steps"], model.profile
        result = advance(model, begin(model, b[0]), b[1:], record=True)
        upstream, terminal = cotangents(model, n)
        ad = pack_gradient(vjp(result.tape, upstream, terminal))
        vector = np.concatenate((b, [getattr(model, name) for name in PHYSICAL]))

        def scalar(v):
            mod = StreamModel(p, *v[-4:])
            return objective(advance(mod, begin(mod, v[0]), v[1:n + 1]), upstream, terminal)

        for eps in PROTOCOL["finite_difference_steps"]:
            plus, minus = np.empty(len(vector)), np.empty(len(vector))
            for index in range(len(vector)):
                delta = np.zeros_like(vector)
                delta[index] = eps
                plus[index], minus[index] = scalar(vector + delta), scalar(vector - delta)
            fd = (plus - minus) / (2 * eps)
            record(f"cold_fd_{case['name']}_{eps}", {"passed": fd_pass(ad, fd),
                   "epsilon": eps, "vector": vector, "plus": plus, "minus": minus,
                   "analytic": ad, "finite_difference": fd, "maximum_error": float(np.max(abs(ad - fd))),
                   "upstream": upstream, "terminal": terminal})
        d = p.quadrature.delay_steps
        cut_sets = [[n], list(range(1, n + 1))]
        cut_sets += [[cut, n] for cut in sorted({d, d + 1, d + 2, n // 2}) if 0 < cut < n]
        for cuts in cut_sets:
            combined = chained(model, b, cuts, upstream, terminal)
            error = float(np.max(abs(combined - ad)))
            record(f"chain_{case['name']}_{'_'.join(map(str, cuts))}", {
                "passed": error <= PROTOCOL["chunk_gradient_absolute_tolerance"],
                "cuts": cuts, "full": ad, "chained": combined, "maximum_error": error})
        translation = float(ad[:n + 1].sum())
        compensation = float(ad[:n + 1] @ (np.arange(n + 1) * p.dt) + ad[-2])
        record("identities_" + case["name"], {
            "passed": abs(translation - terminal["boundary"]) <= 2e-12
                      and abs(compensation - terminal["boundary"]) <= 2e-12,
            "boundary_sum": translation, "drift_slope_compensation": compensation,
            "expected": terminal["boundary"]})

        parent = evaluate(AggregateProfile(np.arange(n + 1) * p.dt, p.refractory, p.nodes, p.cutoff),
                          b, model.initial_margin, model.reset_margin, model.drift, model.sigma)
        old = parent_vjp(parent, np.concatenate(([.21], upstream)), .37)["gradients"]
        old_vector = np.concatenate((old["boundary"], [old[name] for name in PHYSICAL]))
        new_vector = pack_gradient(vjp(result.tape, upstream, {"count": .37}))
        record("parent_vjp_" + case["name"], {
            "passed": bool(np.max(abs(new_vector - old_vector)) <= 2e-12),
            "parent": old_vector, "stream": new_vector,
            "maximum_error": float(np.max(abs(new_vector - old_vector)))})

    model, b = fixture(PROTOCOL["cases"][1])
    n, cut = len(b) - 1, 5
    warm = advance(model, begin(model, b[0]), b[1:cut + 1]).state
    suffix = advance(model, warm, b[cut + 1:], record=True)
    upstream, terminal = cotangents(model, n - cut)
    grad = vjp(suffix.tape, upstream, terminal)
    rng = np.random.default_rng(PROTOCOL["warm_state_direction_seed"])
    for index in range(PROTOCOL["warm_state_direction_count"]):
        dr = warm.density * rng.normal(size=len(warm.density)) * .3
        dq = warm.queue * rng.normal(size=len(warm.queue)) * .2
        dc, db = .1, .03
        dh = rng.normal(size=n - cut) * .02
        dp = rng.normal(size=4) * np.array([.01, .015, .04, .02])
        analytic = float(grad["state"]["density"] @ dr + grad["state"]["queue"] @ dq
                         + grad["state"]["count"] * dc + grad["state"]["boundary"] * db
                         + grad["boundary"] @ dh + np.array([grad["physical"][x] for x in PHYSICAL]) @ dp)

        def score(eps):
            mod = StreamModel(model.profile, *([getattr(model, x) for x in PHYSICAL] + eps * dp))
            state = make_state(mod, warm.step, warm.boundary + eps * db,
                               warm.density + eps * dr, warm.queue + eps * dq, warm.count + eps * dc)
            return objective(advance(mod, state, b[cut + 1:] + eps * dh), upstream, terminal)

        for eps in PROTOCOL["finite_difference_steps"]:
            plus, minus = score(eps), score(-eps)
            fd = (plus - minus) / (2 * eps)
            record(f"warm_direction_{index}_{eps}", {
                "passed": fd_pass(analytic, fd), "epsilon": eps, "plus": plus, "minus": minus,
                "analytic": analytic, "finite_difference": fd, "absolute_error": abs(analytic - fd),
                "directions": {"density": dr, "queue": dq, "count": dc, "boundary": db,
                               "next_boundary": dh, "physical": dp}})
    full = advance(model, begin(model, b[0]), b[1:], record=True)
    upstream, terminal = cotangents(model, n)
    correct = pack_gradient(vjp(full.tape, upstream, terminal))
    for missing in ("density", "queue"):
        wrong = chained(model, b, [3, n], upstream, terminal, omit=missing)
        difference = float(np.max(abs(wrong - correct)))
        record("missing_" + missing + "_gradient", {
            "passed": difference > PROTOCOL["negative_control_minimum_difference"],
            "correct": correct, "wrong": wrong, "maximum_difference": difference})
