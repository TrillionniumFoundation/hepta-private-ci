"""Exact actor adjoints and bounded-proposal tilted paths, with no sampling.

Finite rational models independently compare backward dual differentiation,
forward auxiliary-law occupation, and enumeration of every Bernoulli phase
transition. The generator, costs, preference coefficients and STOP rule are
fixed. This is not a native training run or a deployed generation policy.
"""

import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


DIM = 2
HORIZON = 4
ZERO = (F(0),) * DIM


def exact_text(value):
    """Reversible rational text without a decimal integer conversion limit."""
    return f"{value.numerator:#x}/{value.denominator:#x}"


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def scale(c, a):
    return tuple(c * x for x in a)


@dataclass(frozen=True)
class Dual:
    value: F
    gradient: tuple = ZERO

    @staticmethod
    def lift(x):
        return x if isinstance(x, Dual) else Dual(F(x))

    def __add__(self, other):
        other = self.lift(other)
        return Dual(self.value + other.value, plus(self.gradient, other.gradient))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, scale(F(-1), self.gradient))

    def __sub__(self, other):
        return self + -self.lift(other)

    def __rsub__(self, other):
        return self.lift(other) + -self

    def __mul__(self, other):
        other = self.lift(other)
        return Dual(
            self.value * other.value,
            plus(scale(other.value, self.gradient), scale(self.value, other.gradient)),
        )

    __rmul__ = __mul__

    def reciprocal(self):
        return Dual(1 / self.value, scale(-1 / self.value**2, self.gradient))

    def __truediv__(self, other):
        return self * self.lift(other).reciprocal()

    def __rtruediv__(self, other):
        return self.lift(other) * self.reciprocal()


def fixture(index):
    rows = {}
    for t in range(HORIZON):
        for x in range(2):
            instant = F(0) if index % 8 == 0 else F(4 + (index + t + x) % 3, 10)
            rows[t, x] = {
                "instant": instant,
                "beta": 1 - instant,
                "stop": t > 0 and (index + 2 * t + x) % 13 == 0,
                "stop_value": F(10 + (index + t + x) % 9, 10),
                "actor": Dual(
                    F(2 + (index + 3 * t + x) % 5, 10),
                    (
                        F((-1) ** (t + x) * (1 + index % 2), 20),
                        F((-1) ** (index + x) * (1 + t % 2), 25),
                    ),
                ),
                "high": (
                    F(1 + (index + t + x) % 6, 10),
                    F(4 + (index + 2 * t + 3 * x) % 6, 10),
                ),
            }
    terminal = {
        (HORIZON, 0): F(10 + index % 3, 10),
        (HORIZON, 1): F(14 + index % 5, 10),
    }
    return rows, terminal


def edges(row):
    for action in (0, 1):
        actor = row["actor"] if action else 1 - row["actor"]
        score = scale(1 / actor.value, actor.gradient)
        for y in (0, 1):
            probability = row["high"][action] if y else 1 - row["high"][action]
            yield (action, y), actor * probability, score


def backward_values(rows, terminal):
    values = {key: Dual(value) for key, value in terminal.items()}
    for state in reversed(list(rows)):
        row, t = rows[state], state[0]
        if row["stop"]:
            values[state] = Dual(row["stop_value"])
        else:
            q = sum(
                (
                    probability / values[t + 1, edge[1]]
                    for edge, probability, _ in edges(row)
                ),
                Dual(F(0)),
            )
            values[state] = row["instant"] + row["beta"] / q
    return values


def ideal_row(row, t, continuation):
    if row["stop"]:
        return {}, F(1), F(0), F(0)
    q = sum(
        probability.value / continuation[t + 1, edge[1]]
        for edge, probability, _ in edges(row)
    )
    kappa = row["beta"] / (row["beta"] + row["instant"] * q)
    alive = {
        edge: kappa * probability.value / (q * continuation[t + 1, edge[1]])
        for edge, probability, _ in edges(row)
    }
    assert sum(alive.values()) == kappa
    return alive, 1 - kappa, q, kappa


def enumerate_phase_sampler(row, t, continuation, lower, cap):
    """Enumerate one shared proposal budget; no q or normalizer input.

    RACE may become ALIVE before a proposal. Acceptance in RACE kills;
    acceptance in ALIVE returns the edge. A cap exhaustion kills. Each
    unabsorbed round makes exactly one original-kernel proposal.
    """
    if row["stop"]:
        return {}, F(1), F(0), F(0)
    a = row["beta"] * lower / (row["beta"] * lower + row["instant"])
    race, live, killed, calls = F(1), F(0), F(0), F(0)
    accepted = {edge: F(0) for edge, _, _ in edges(row)}
    for _ in range(cap):
        calls += race + live
        candidate_live, candidate_race = live + a * race, (1 - a) * race
        next_race, next_live = F(0), F(0)
        for edge, probability, _ in edges(row):
            accept = lower / continuation[t + 1, edge[1]]
            assert 0 < accept <= 1
            killed += candidate_race * probability.value * accept
            accepted[edge] += candidate_live * probability.value * accept
            next_race += candidate_race * probability.value * (1 - accept)
            next_live += candidate_live * probability.value * (1 - accept)
        race, live = next_race, next_live
    cap_exhaustion = race + live
    killed += cap_exhaustion
    assert sum(accepted.values()) + killed == 1 and calls <= cap
    return accepted, killed, calls, cap_exhaustion


def tv(left, right):
    alive_l, dead_l = left[:2]
    alive_r, dead_r = right[:2]
    return (
        abs(dead_l - dead_r)
        + sum(
            abs(alive_l.get(k, F(0)) - alive_r.get(k, F(0)))
            for k in set(alive_l) | set(alive_r)
        )
    ) / 2


def path_statistics(rows, transition, proposal_cost):
    means = {(HORIZON, x): ZERO for x in range(2)}
    second = {(HORIZON, x): ((F(0), F(0)), (F(0), F(0))) for x in range(2)}
    costs = {(HORIZON, x): F(0) for x in range(2)}
    for state in reversed(list(rows)):
        t, row = state[0], rows[state]
        mean, moment, cost = (
            ZERO,
            [[F(0) for _ in range(DIM)] for _ in range(DIM)],
            proposal_cost[state],
        )
        scores = {edge: score for edge, _, score in edges(row)}
        for edge, probability in transition[state][0].items():
            child, reward = (t + 1, edge[1]), scale(F(-1), scores[edge])
            mean = plus(mean, scale(probability, plus(reward, means[child])))
            cost += probability * costs[child]
            for i in range(DIM):
                for j in range(DIM):
                    moment[i][j] += probability * (
                        reward[i] * reward[j]
                        + reward[i] * means[child][j]
                        + means[child][i] * reward[j]
                        + second[child][i][j]
                    )
        means[state], second[state], costs[state] = (
            mean,
            tuple(map(tuple, moment)),
            cost,
        )
    return means, second, costs


def forward_occupation(rows, transition):
    occupancy, gradient, absorbed = {(0, 0): F(1)}, ZERO, F(0)
    for state, row in rows.items():
        mass = occupancy.get(state, F(0))
        alive, killed = transition[state][:2]
        absorbed += mass * killed
        scores = {edge: score for edge, _, score in edges(row)}
        for edge, probability in alive.items():
            weight, child = mass * probability, (state[0] + 1, edge[1])
            gradient = plus(gradient, scale(-weight, scores[edge]))
            occupancy[child] = occupancy.get(child, F(0)) + weight
    absorbed += sum(occupancy.get((HORIZON, x), F(0)) for x in range(2))
    assert absorbed == 1
    return gradient


def actor_bounds(rows):
    return [
        max(
            sum(abs(z) for z in score)
            for x in range(2)
            for _, _, score in edges(rows[t, x])
        )
        for t in range(HORIZON)
    ]


def coupling_bound(bounds, deltas):
    accumulated, result = F(0), F(0)
    for bound, error in zip(bounds, deltas, strict=True):
        accumulated = min(F(1), accumulated + error)
        result += 2 * bound * accumulated
    return result


def run_reference():
    output, checks, differing_physical = [], 0, 0
    caps = (1, 2, 3, 6, 12)
    ratio = F(21, 20) ** 2
    critic_tv_bound = (ratio - 1) / (ratio + 1)
    for index in range(32):
        rows, terminal = fixture(index)
        dual = backward_values(rows, terminal)
        exact = {s: value.value for s, value in dual.items()}
        truth = {s: ideal_row(row, s[0], exact) for s, row in rows.items()}
        no_cost = {s: F(0) for s in rows}
        means, seconds, _ = path_statistics(rows, truth, no_cost)
        desired = scale(1 / dual[0, 0].value, dual[0, 0].gradient)
        assert means[0, 0] == desired == forward_occupation(rows, truth)
        bounds = actor_bounds(rows)
        second_trace = sum(seconds[0, 0][i][i] for i in range(DIM))
        variance_trace = second_trace - sum(g * g for g in desired)
        assert 0 <= variance_trace <= second_trace <= sum(bounds) ** 2
        physical = {
            s: ({edge: probability.value for edge, probability, _ in edges(row)}, F(0))
            if not row["stop"]
            else ({}, F(1))
            for s, row in rows.items()
        }
        wrong = path_statistics(rows, physical, no_cost)[0][0, 0]
        assert wrong == ZERO
        differing_physical += wrong != desired
        model_result = {
            "model": index,
            "root_value": exact_text(exact[0, 0]),
            "log_value_dual_gradient": list(map(exact_text, desired)),
            "exact_auxiliary_gradient_variance_trace": exact_text(variance_trace),
            "cases": [],
        }
        for perturb in (False, True):
            critic = {
                s: v * (ratio if (index + s[0] + s[1]) % 2 else 1 / ratio)
                if perturb and s[0] < HORIZON and not rows[s]["stop"]
                else v
                for s, v in exact.items()
            }
            lower, upper = min(critic.values()), max(critic.values())
            rho = 1 - lower / upper
            approximate = {s: ideal_row(row, s[0], critic) for s, row in rows.items()}
            eps_tv = critic_tv_bound if perturb else F(0)
            assert all(tv(truth[s], approximate[s]) <= eps_tv for s in rows)
            exact_costs = {
                s: 1 / (lower * approximate[s][2]) if not rows[s]["stop"] else F(0)
                for s in rows
            }
            uncapped_cost = path_statistics(rows, approximate, exact_costs)[2][0, 0]
            assert uncapped_cost <= HORIZON * upper / lower
            for cap in caps:
                capped, costs = {}, {}
                maximum_tv, cap_fail = F(0), F(0)
                for s, row in rows.items():
                    t = s[0]
                    actual = enumerate_phase_sampler(row, t, critic, lower, cap)
                    capped[s], costs[s] = actual[:2], actual[2]
                    if row["stop"]:
                        assert actual == ({}, F(1), F(0), F(0))
                        continue
                    ideal = approximate[s]
                    q, kappa = ideal[2:]
                    p = lower * q
                    a = row["beta"] * lower / (row["beta"] * lower + row["instant"])
                    b, d = 1 - a, 1 - p
                    alive = kappa - d**cap + (1 - kappa) * (b * d) ** cap
                    assert sum(actual[0].values()) == alive
                    for edge in actual[0]:
                        assert actual[0][edge] == ideal[0][edge] * alive / kappa
                    assert actual[2] == (1 - d**cap) / p
                    assert actual[3] == d**cap
                    error = tv(actual, ideal)
                    assert error == d**cap - (1 - kappa) * (b * d) ** cap <= rho**cap
                    assert tv(actual, truth[s]) <= min(F(1), eps_tv + rho**cap)
                    maximum_tv, cap_fail = (
                        max(maximum_tv, error),
                        max(cap_fail, actual[3]),
                    )
                    checks += 1
                estimates, _, effort = path_statistics(rows, capped, costs)
                assert estimates[0, 0] == forward_occupation(rows, capped)
                bias = sum(
                    abs(a - b) for a, b in zip(estimates[0, 0], desired, strict=True)
                )
                deltas = [
                    max(tv(truth[t, x], capped[t, x]) for x in range(2))
                    for t in range(HORIZON)
                ]
                bound = coupling_bound(bounds, deltas)
                assert bias <= bound and effort[0, 0] <= min(
                    HORIZON * cap, HORIZON * upper / lower
                )
                model_result["cases"].append(
                    {
                        "critic_perturbed": perturb,
                        "cap": cap,
                        "mean_gradient": list(map(exact_text, estimates[0, 0])),
                        "L1_bias": exact_text(bias),
                        "actual_transition_TV_coupling_bound": exact_text(bound),
                        "maximum_extra_kill_TV": exact_text(maximum_tv),
                        "maximum_cap_exhaustion_probability": exact_text(cap_fail),
                        "expected_original_kernel_proposals": exact_text(effort[0, 0]),
                        "hard_path_proposal_limit": HORIZON * cap,
                    }
                )
        output.append(model_result)
    return {
        "schema": "hepta.harmonic-actor.tilted-path-exact-reference.v1",
        "status": "passed",
        "models": output,
        "counts": {
            "finite_models": 32,
            "actor_directions": DIM,
            "exact_dual_and_two_occupation_matches": 32,
            "capped_path_cases": 32 * 2 * len(caps),
            "independent_phase_row_enumerations": checks,
            "wrong_unweighted_physical_score_counterexamples": differing_physical,
        },
        "exact_rational_encoding": "signed hexadecimal numerator / positive hexadecimal denominator; int(component, 16)",
        "critic_ratio_bound": exact_text(ratio),
        "whole_killed_transition_TV_bound": exact_text(critic_tv_bound),
        "scope": {
            "neural_calls": 0,
            "random_draws": 0,
            "optimizer_updates": 0,
            "native_runtime_proposal_cost_measured": False,
            "generator_frozen": True,
            "fixed_STOP_boundary": True,
            "uniform_native_critic_or_score_bound_proven": False,
            "auxiliary_path_is_not_deployed_output_law": True,
            "finite_cap_gradient_claimed_exact": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run_reference()
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "counts": result["counts"],
                "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
