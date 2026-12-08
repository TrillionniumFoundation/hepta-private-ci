"""Deterministic, exact toy circuits; no inference about production cells."""

from fractions import Fraction as Q
import json
import random

from stability import check_gain, matvec, perturbation_bound, weighted_norm


MATRIX = ((Q(1, 2), Q(2)), (Q(0), Q(1, 4)))
WEIGHTS = (Q(8), Q(1))
KAPPA = Q(3, 4)
BIAS = (Q(1), Q(1))
FIXED_POINT = (Q(22, 3), Q(4, 3))


def error(state):
    return weighted_norm(tuple(x - y for x, y in zip(state, FIXED_POINT)), WEIGHTS)


def asynchronous(seed, steps=128, delay=3, mode="bounded_fair"):
    """One component update per event, with independently stale input reads."""
    if steps < 4 or delay < 0 or mode not in {"bounded_fair", "unfair", "stale_forever"}:
        raise ValueError("invalid simulation settings")
    rng = random.Random(seed)
    schedule = []
    while len(schedule) < steps:
        block = [0, 1]
        rng.shuffle(block)
        schedule.extend(block)
    schedule = [0] * steps if mode == "unfair" else schedule[:steps]
    history, maximum_age = [(Q(0), Q(0))], 0
    for t, component in enumerate(schedule):
        reads = [0 if mode == "stale_forever" else max(0, t - rng.randint(0, delay))
                 for _ in range(2)]
        maximum_age = max(maximum_age, *(t - index for index in reads))
        state = list(history[-1])
        state[component] = BIAS[component] + sum(
            MATRIX[component][j] * history[reads[j]][j] for j in range(2))
        history.append(tuple(state))
    fair = all(set(schedule[t:t + 3]) == {0, 1} for t in range(steps - 2))
    errors = [error(state) for state in history]
    return {
        "seed": seed, "mode": mode, "events": steps,
        "fair_window": 3, "fair_window_verified": fair,
        "declared_maximum_age": delay, "observed_maximum_age": maximum_age,
        "bounded_age_verified": maximum_age <= delay,
        "final_weighted_error_approx": float(errors[-1]),
        "exact_error_below_1e_8": errors[-1] < Q(1, 100_000_000),
        "synchronous_per_event_rate_fails": any(
            value > KAPPA ** t * errors[0] for t, value in enumerate(errors)),
    }


def run():
    state, initial_error, sync_valid = (Q(0), Q(0)), error((Q(0), Q(0))), True
    for step in range(1, 65):
        state = tuple(x + b for x, b in zip(matvec(MATRIX, state), BIAS))
        sync_valid = sync_valid and error(state) <= KAPPA ** step * initial_error
    unstable = ((Q(1, 2), Q(3, 4)), (Q(3, 4), Q(1, 2)))
    unstable_state = (Q(1), Q(1))
    for _ in range(32):
        unstable_state = matvec(unstable, unstable_state)
    epsilon = Q(1, 8)
    # Scalar maps F(x)=3*x/4 and G(x)=3*x/4+1/4, weighted by v=2.
    shifted_fixed_point = Q(1, 4) / (1 - KAPPA)
    shift = weighted_norm((shifted_fixed_point,), (2,))
    bound = perturbation_bound(epsilon, KAPPA)
    bounded_runs = [asynchronous(seed) for seed in range(10)]
    unfair, stale = asynchronous(0, mode="unfair"), asynchronous(0, mode="stale_forever")
    result = {
        "scope": "exact_linear_research_examples_only",
        "nonnormal": {
            "spectral_radius_from_triangular_diagonal": "1/2",
            "ordinary_row_sums": [str(sum(row)) for row in MATRIX],
            "unweighted_check": check_gain(MATRIX, (1, 1), KAPPA),
            "weighted_check": check_gain(MATRIX, WEIGHTS, KAPPA),
            "synchronous_bound_verified_64_steps": sync_valid,
            "final_weighted_error_approx": float(error(state)),
        },
        "feedback_negative_control": {
            "isolated_self_gains": ["1/2", "1/2"], "closed_loop_eigenvalue": "5/4",
            "gain_check": check_gain(unstable, (1, 1), KAPPA),
            "growth_after_32_steps": str(unstable_state[0]),
        },
        "tight_perturbation_example": {"epsilon": str(epsilon), "bound": str(bound),
                                      "observed_shift": str(shift), "equality": shift == bound},
        "asynchronous": bounded_runs, "missing_fairness_control": unfair,
        "unbounded_staleness_control": stale,
    }
    result["all_expected_checks"] = (
        sync_valid and shift == bound and unstable_state[0] == Q(5, 4) ** 32
        and all(r["fair_window_verified"] and r["bounded_age_verified"]
                and r["exact_error_below_1e_8"] for r in bounded_runs)
        and not unfair["fair_window_verified"] and not unfair["exact_error_below_1e_8"]
        and not stale["bounded_age_verified"] and not stale["exact_error_below_1e_8"])
    return result


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["all_expected_checks"] else 1)
