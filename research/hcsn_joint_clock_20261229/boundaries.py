"""Constructed admissible services and counterexamples. No natural examples."""
from replay import np, softmax, parameters, forward, boundary, data, update


def collisions():
    rows = []
    # Same mask, opposite visible features, same context. Nullspace is exact over the reals.
    for seed, w in [(281601, 3), (281603, 3), (281606, 4), (281607, 4)]:
        p = parameters(seed=seed, w=w)
        assert not np.any(p["mode_embedding"])
        a = np.c_[p["encoders.0.weight"], p["encoders.1.weight"]]
        bias = [p[f"encoders.{i}.bias"] for i in range(2)]
        # Nonzero encoder biases break odd symmetry around the origin.
        # Find offsets z so E0*z0+b0 = -(E1*z1+b1), then move along the nullspace.
        origin, _, rank, _ = np.linalg.lstsq(a, -sum(bias), rcond=None)
        assert rank == w
        direction = np.eye(6)[0]-np.linalg.lstsq(a, a[:, 0], rcond=None)[0]
        assert np.linalg.norm(direction) > 1e-10
        direction /= np.linalg.norm(direction)
        x = np.zeros((2, 4, 3))
        x[:, :2] = np.stack([origin+direction, origin-direction]).reshape(2, 2, 3)
        mask = np.tile([True, True, False, False], (2, 1))
        pre = [x[:, i] @ p[f"encoders.{i}.weight"].T+bias[i] for i in range(2)]
        residual = np.max(np.abs(sum(pre)))
        out = forward(p, x, mask, 4)
        diff = lambda k: float(np.max(np.abs(out[k][0]-out[k][1])))
        floor = np.mean((x[0, :2]-x[1, :2])**2)/4
        assert abs(floor-1/6) < 1e-14 and max(residual, diff("shares"), diff("prediction")) < 1e-12
        # Disjoint blocks with width 12 implement [tanh(x_0),...,tanh(x_3)] / count.
        block = np.tanh(x).reshape(2, -1)/2
        rows.append(dict(seed=seed, width=w, concatenated_rank=int(rank), real_dimension=6-w,
                         max_absolute_input=float(np.abs(x).max()), max_opposition_residual=residual,
                         max_prediction_difference=diff("prediction"), max_share_difference=diff("shares"),
                         visible_reconstruction_mse_floor_exact=1/6, disjoint_context_gap=float(np.linalg.norm(block[0]-block[1]))))
    return rows


def calibration_model():
    # Initial b=1/4,a=4/9, direct boundary readout, frozen drive and clock.
    p = {k: np.zeros_like(v) for k, v in parameters(w=1, d=1).items()}
    p["initializer.bias"][:] = np.tile(np.log([1/3, 4/5]), 4)
    for m in range(4):
        p[f"rates.{m}.bias"][0] = .825
        p[f"readouts.{m}.weight"][0, 0] = 1
    return p


def sequencing():
    # Drive in mode B depends on mode A's prestate. Two schedules, equal per-mode totals.
    p = calibration_model()
    x = np.zeros((1, 4, 1))
    mask = np.array([[True, False, False, False]])
    cyclic = np.eye(5)[:4]
    equal = np.tile([.25]*4+[0.], (4, 1))
    y = [forward(p, x, mask, 4, forced=s[None])["prediction"] for s in (cyclic, equal)]
    constant_gap = float(abs(y[0]-y[1]).max())
    assert constant_gap < 2e-14
    p["rates.1.bias"][0] += 3.
    p["rates.1.weight"][0, 1] = -12.
    target = boundary([.5, .5, 0., 0.])
    def compare(interior):
        steps = np.eye(5)[:2]
        if interior:
            steps = .0075 + .9625*steps
        rows = {}
        for name, schedule in (("A_B", steps), ("B_A", steps[::-1]),
                               ("even", np.tile(steps.mean(0), (2, 1)))):
            if interior:
                # Finite policy logits depend only on the existing step/H feature.
                p["actor.bias"][:] = np.log(schedule[0])
                p["actor.weight"][:, -2] = 2*np.log(schedule[1]/schedule[0])
                forced = None
            else:
                forced = schedule[None]
            a, b = [forward(p, x, mask, 2, forced=forced, matrix=f) for f in (False, True)]
            assert np.max(abs(a["shares"][0]-schedule)) < 1e-14
            result = a["prediction"][0, :, 0]
            assert np.max(abs(a["states"]-b["states"])) < 2e-14
            rows[name] = dict(boundaries=result.tolist(), mse=np.mean((result-target)**2),
                              spent=float(a["spent"][0]))
        assert rows["B_A"]["mse"] < rows["even"]["mse"] < rows["A_B"]["mse"]
        return dict(mean_shares=steps.mean(0).tolist(), schedules=rows)
    return dict(constant_equal_vs_cycle_gap=constant_gap, target=target.tolist(),
                forced=compare(False), finite_actor=compare(True))


def obligations():
    # Four external request masks, identical model inputs, constant rates. Prices zero.
    # Active outputs alone are scored. No feature or target is appended to the input.
    want = boundary(1.)
    aware = .96*np.eye(4, 5)+.01*(1-np.eye(4, 5))
    p = calibration_model()
    x = np.zeros((4, 4, 1))
    masks = np.tile([True, False, False, False], (4, 1))
    scores = {}
    for k, q in (("blind_infimum", np.tile([.25]*4+[0.], (4, 1))),
                 ("blind_interior", np.tile([.2475]*4+[.01], (4, 1))),
                 ("requested_interior", aware), ("requested_vertex", np.eye(4, 5))):
        f = forward(p, x, masks, 1, forced=q[:, None])
        valid = f["prediction"][:, :, 0].diagonal()
        scores[k] = float(np.mean((valid-want)**2))
    assert scores["requested_vertex"] < 1e-28
    assert scores["requested_interior"] < scores["blind_infimum"] < scores["blind_interior"]
    # For comparison at equal per-row spend .99 use .96 on requested + .01 on other 3.
    x, mask = data()
    idle = np.broadcast_to(np.eye(5)[4], (len(x), 4, 5))
    result = forward(parameters(), x, mask, 4, forced=idle)
    assert not result["spent"].any()
    assert np.array_equal(result["states"][:, 0], result["states"][:, -1])
    assert np.ptp(result["prediction"], axis=0).max() > 0
    return dict(singleton_target=want, external_request_costs=scores,
                same_spend_cost_ratio=scores["blind_interior"]/scores["requested_interior"],
                zero_spend_max_prediction_range=float(np.ptp(result["prediction"], axis=0).max()))


def machine():
    cases = {}
    for dtype in (np.float32, np.float64):
        eps = float(np.finfo(dtype).eps)
        forced = np.array([.25]*3+[.25+32*eps, 0.], dtype=dtype)
        assert abs(float(forced.sum())-1) <= 64*eps
        overflow = float(8*forced[:4].sum())-8
        assert overflow > 0
        logits = np.array([-1000., 0., 0., 0., 0.], dtype=dtype)
        shares = softmax(logits)
        assert shares[0] == 0 and shares.sum() == 1
        tiny = dtype(1e-25)
        dt = np.array([.425*tiny], dtype=dtype)
        b = np.array([.25], dtype=dtype)
        a = np.array([4/9], dtype=dtype)
        nxt = update(b, a, np.array([.825], dtype=dtype), dt)
        assert dt[0] > np.finfo(dtype).tiny
        assert np.array_equal(b, nxt[0]) and np.array_equal(a, nxt[1])
        cases[dtype.__name__] = dict(tolerance_abs=64*eps, accepted_forced_share_sum=float(forced.sum()),
                                     overspend_B8_H1=overflow, inactive_finite_logit=float(shares[0]),
                                     positive_normal_dt_no_state_change=float(dt[0]))
    return cases


def evidence():
    return dict(context_collisions=collisions(), order=sequencing(), requests=obligations(), arithmetic=machine())
