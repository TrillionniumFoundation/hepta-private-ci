"""Predeclared two-parameter cases and an independent integer replay oracle.

No search, sampled inputs, adaptation, native loading, or module-level evaluation.
This reference is used only to check the frozen finite cases.
"""

Q = 1 << 24
B = 4 * Q
OFFSETS = ((1, 0), (-1, 0), (0, 1), (0, -1),
           (2, 0), (-2, 0), (0, 2), (0, -2))
ETAS = (Q, Q // 4, Q // 16)
FIRST_IMPROVEMENT = {
    "full_trace_blind_spot": 2,
    "output_plateau": 6,
    "theta0_plus_one_blind": 0,
    "theta0_minus_one": 1,
    "theta0_plus_two_plateau": 4,
    "theta0_minus_two_plateau": 5,
    "theta1_minus_one": 3,
    "theta1_minus_two": 7,
}
LEGAL_BOUNDARY_COUNTS = {
    "upper_corner": 4, "lower_corner": 4, "near_opposite_corners": 6,
}


def _record(name, matrices, inputs, target, theta=(0, 0)):
    return dict(name=name, parameter_version=name + ":theta-v1",
                initial_state_q24=[0, 0], theta_q24=list(theta),
                target_q24=target, A_lower_q24=[list(row) for row in matrices],
                u_q24=[list(row) for row in inputs])


def new_records():
    """Ten literal mechanism records, fixed before any qualification run."""
    positive_cross = ((0, 0, 0), (0, Q // 4, 0))
    cross_input = ((Q, 0), (0, 0))
    return [
        _record("theta0_plus_one_blind",
                ((0, 0, 0), (0, Q // 4, 0), (0, Q // 4, Q // 2)),
                ((Q // 2, 0), (-Q // 4, 0), (0, 0)), -1),
        _record("theta0_minus_one", positive_cross, cross_input, -1),
        _record("theta0_plus_two_plateau", positive_cross, cross_input, 1, (2, 0)),
        _record("theta0_minus_two_plateau", ((0, 0, 0), (0, -Q // 4, 0)),
                cross_input, 1, (-2, 0)),
        _record("theta1_minus_one", ((0, 0, 0),), ((0, Q // 2),), -1),
        _record("theta1_minus_two", ((0, 0, 0),), ((0, -Q // 2),), 1),
        _record("upper_corner", ((0, 0, 0),), ((0, 0),), 1, (Q, Q)),
        _record("lower_corner", ((0, 0, 0),), ((0, 0),), 1, (-Q, -Q)),
        _record("near_opposite_corners", ((0, 0, 0),), ((0, 0),),
                1, (Q - 1, -Q + 1)),
        _record("radius_three_counterexample", positive_cross, cross_input, 1, (1, 0)),
    ]


def stencil_plan(record):
    original = tuple(record["theta_q24"])
    return tuple(dict(ordinal=i, axis=0 if delta[0] else 1,
                      offset=delta[0] or delta[1],
                      theta=tuple(a + b for a, b in zip(original, delta, strict=True)),
                      admissible=all(abs(a + b) <= Q
                                     for a, b in zip(original, delta, strict=True)))
                 for i, delta in enumerate(OFFSETS))


def integer_path(record, theta):
    """Direct unrolled integer equations, separate from the Fraction matrix oracle."""
    x0, x1 = record["initial_state_q24"]
    e00 = e01 = e10 = e11 = z0 = z1 = 0
    path = []
    for (a, c, d), (u0, u1) in zip(record["A_lower_q24"], record["u_q24"], strict=True):
        next_state = (
            (a * x0 + u0 * theta[0]) // Q,
            (c * x0 + d * x1 + u1 * theta[1]) // Q,
            (a * e00 + u0 * Q) // Q,
            (a * e01) // Q,
            (c * e00 + d * e10) // Q,
            (c * e01 + d * e11 + u1 * Q) // Q,
            (a * z0 + u0 * Q) // Q,
            (d * z1 + u1 * Q) // Q,
        )
        x0, x1, e00, e01, e10, e11, z0, z1 = next_state
        path.append(next_state)
    return tuple(path)


def replay_value(record, theta):
    path = integer_path(record, theta)
    return dict(theta=tuple(theta), path=path, final=path[-1],
                loss_numerator=(path[-1][1] - record["target_q24"]) ** 2)


def trace_reference(record, policy):
    baseline = replay_value(record, tuple(record["theta_q24"]))
    view = baseline["final"][4:6] if policy == "full" else (0, baseline["final"][7])
    residual = baseline["final"][1] - record["target_q24"]
    signal = tuple(residual * item // Q for item in view)
    rows = []
    for eta in ETAS:
        raw = tuple((original * Q - eta * item) // Q
                    for original, item in zip(record["theta_q24"], signal, strict=True))
        theta = tuple(max(-Q, min(Q, item)) for item in raw)
        value = replay_value(record, theta)
        if value["loss_numerator"] < baseline["loss_numerator"]:
            reason = "STRICT_DECREASE"
        elif value["loss_numerator"] > baseline["loss_numerator"]:
            reason = "LOSS_INCREASE"
        elif theta != baseline["theta"]:
            reason = "LOSS_EQUAL"
        elif signal == (0, 0):
            reason = "ZERO_PROPOSAL"
        elif raw == baseline["theta"]:
            reason = "PARAMETER_ROUNDING_NOOP"
        else:
            reason = "BOUND_CLIP_NOOP"
        rows.append(dict(eta=eta, signal=signal, raw_theta=raw, theta=theta,
                         reason=reason, evaluation=value))
    selected = next((i for i, row in enumerate(rows)
                     if row["evaluation"]["loss_numerator"] < baseline["loss_numerator"]), None)
    value = baseline if selected is None else rows[selected]["evaluation"]
    return dict(baseline=baseline, view=view, candidates=tuple(rows),
                selection=dict(accepted=selected is not None, selected_index=selected,
                               theta=value["theta"], loss_numerator=value["loss_numerator"]))


def policy_reference(record, policy):
    old = trace_reference(record, policy)
    if old["selection"]["accepted"]:
        return dict(old=old, stage="trace", selection=old["selection"], stencil=(),
                    neighborhood_conclusion="not_evaluated")
    if old["baseline"]["loss_numerator"] == 0:
        return dict(old=old, stage="zero_loss", selection=old["selection"], stencil=(),
                    neighborhood_conclusion="nonnegative_loss_lower_bound")
    rows = []
    for item in stencil_plan(record):
        rows.append(dict(candidate=item,
                         evaluation=replay_value(record, item["theta"]) if item["admissible"] else None))
    selected = next((row for row in rows if row["evaluation"] is not None
                     and row["evaluation"]["loss_numerator"] < old["baseline"]["loss_numerator"]), None)
    value = old["baseline"] if selected is None else selected["evaluation"]
    return dict(old=old, stage="stencil", stencil=tuple(rows),
                selection=dict(accepted=selected is not None,
                               selected_index=None if selected is None else selected["candidate"]["ordinal"],
                               theta=value["theta"], loss_numerator=value["loss_numerator"]),
                neighborhood_conclusion="no_declared_neighbor_descent" if selected is None
                                        else "strict_declared_neighbor_descent")

