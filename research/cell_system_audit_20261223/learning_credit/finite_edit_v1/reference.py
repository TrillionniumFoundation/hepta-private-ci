"""Independent rational matrix replay and a finite-edit rounding certificate."""

from fractions import Fraction as F

from native_client import Q, require


def oracle(episode, theta):
    state = episode.initial + (0,) * 6
    path = []
    for (a, c, d), u in zip(episode.matrices, episode.inputs, strict=True):
        matrix = ((F(a, Q), F(0)), (F(c, Q), F(d, Q)))
        full = ((state[2], state[3]), (state[4], state[5]))
        forward = tuple(sum(matrix[i][k] * state[k] for k in range(2)) + F(u[i] * theta[i], Q)
                        for i in range(2))
        trace = tuple(sum(matrix[i][k] * full[k][j] for k in range(2)) + (u[i] if i == j else 0)
                      for i in range(2) for j in range(2))
        diagonal = tuple(matrix[i][i] * state[6 + i] + u[i] for i in range(2))
        state = tuple(value.numerator // value.denominator for value in forward + trace + diagonal)
        path.append(state)
    return tuple(path)


def check_replay(episode, value, baseline=None):
    path = oracle(episode, value["theta"])
    require(value["path"] == path and value["final"] == path[-1], "independent rational replay parity")
    require(value["loss_numerator"] == (path[-1][1] - episode.target) ** 2, "exact terminal loss")
    if baseline is not None:
        require(value["final"][2:] == baseline["final"][2:], "fixed exogenous trace identity")


def certificate(episode, baseline, candidate, view):
    s = F(0)
    for a, c, d in episode.matrices:
        s = F(max(abs(a), abs(c) + abs(d)), Q) * s + 1
    delta = tuple(F(new - old, Q) for new, old in zip(candidate["theta"], episode.theta, strict=True))
    full = tuple(F(value, Q) for value in baseline["final"][4:6])
    row = tuple(F(value, Q) for value in view)
    predicted = sum(v * step for v, step in zip(row, delta, strict=True))
    omitted = abs(sum((v - w) * step for v, w, step in zip(full, row, delta, strict=True)))
    bound = s / Q * (1 + sum(map(abs, delta))) + omitted
    actual = F(candidate["final"][1] - baseline["final"][1], Q)
    residual = F(baseline["final"][1] - episode.target, Q)
    upper = ((abs(residual + predicted) + bound) ** 2 - residual**2) / 2
    loss_change = F(candidate["loss_numerator"] - baseline["loss_numerator"], 2 * Q * Q)
    require(abs(actual - predicted) <= bound, "finite-edit state bound")
    require(loss_change <= upper, "finite-edit loss bound")
    return dict(S=str(s), delta_real=[str(v) for v in delta], predicted_change=str(predicted),
                actual_change=str(actual), state_error_bound=str(bound), omitted_path_term=str(omitted),
                actual_loss_change=str(loss_change), loss_change_upper=str(upper),
                sufficient_descent=upper < 0)


def check_named_cases(rows, require_check):
    by_name = {row["name"]: row for row in rows}
    cross = by_name["crossed_impulse"]
    require_check(cross["policies"]["full"]["selection"]["accepted"]
                  and not cross["policies"]["diagonal"]["selection"]["accepted"], "cross-block omitted proposal")
    for policy in ("full", "diagonal"):
        overshoot = by_name["overshoot_recovery"]["policies"][policy]
        require_check(overshoot["candidates"][0]["reason"] == "LOSS_INCREASE"
                      and overshoot["selection"]["selected_index"] == 1, "large-step rejection")
        plateau = by_name["output_plateau"]["policies"][policy]
        require_check(plateau["candidates"][0]["evaluation"]["theta"] == (0, 1)
                      and plateau["candidates"][0]["reason"] == "LOSS_EQUAL"
                      and not plateau["selection"]["accepted"], "actual changed parameter with equal quantized loss")
        for name in ("already_exact", "unreachable_output", "clipped_stall", "full_trace_blind_spot"):
            require_check(not by_name[name]["policies"][policy]["selection"]["accepted"], f"retained negative case: {name}")
        clipped = by_name["clipped_improvement"]["policies"][policy]
        require_check(clipped["selection"]["accepted"] and clipped["selection"]["theta"] == (0, Q), "actual clipped descent")
    blind = by_name["full_trace_blind_spot"]
    require_check(blind["baseline"]["final"][4:6] == (0, 0) and blind["baseline"]["loss_numerator"] == 1
                  and blind["diagnostic_witness"]["evaluation"]["loss_numerator"] == 0
                  and not blind["diagnostic_witness"]["eligible_for_policy_selection"], "full trace misses finite quantized descent")
