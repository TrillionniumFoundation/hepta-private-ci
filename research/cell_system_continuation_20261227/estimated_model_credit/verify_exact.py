"""Exact fixed-model credit and finite-step bounds; no training or native calls."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

ZERO, ONE = F(0), F(1)
R, BETA, KAPPA, VMAX, BOUND = F(1, 5), F(3, 5), F(9, 10), ONE, F(9, 10)


class Jet:
    """Two-variable value, first derivative and symmetric second derivative."""
    def __init__(self, value, gradient=None, hessian=None):
        self.value = F(value)
        self.gradient = gradient if gradient is not None else [ZERO, ZERO]
        self.hessian = hessian if hessian is not None else [[ZERO, ZERO], [ZERO, ZERO]]

    @staticmethod
    def cast(other):
        return other if isinstance(other, Jet) else Jet(other)

    def __add__(self, other):
        other = self.cast(other)
        return Jet(self.value + other.value,
                   [self.gradient[i] + other.gradient[i] for i in range(2)],
                   [[self.hessian[i][j] + other.hessian[i][j] for j in range(2)] for i in range(2)])

    __radd__ = __add__

    def __neg__(self):
        return self * -ONE

    def __sub__(self, other):
        return self + -self.cast(other)

    def __rsub__(self, other):
        return self.cast(other) + -self

    def __mul__(self, other):
        other = self.cast(other)
        return Jet(self.value * other.value,
                   [self.gradient[i] * other.value + self.value * other.gradient[i] for i in range(2)],
                   [[self.hessian[i][j] * other.value + self.gradient[i] * other.gradient[j]
                     + self.gradient[j] * other.gradient[i] + self.value * other.hessian[i][j]
                     for j in range(2)] for i in range(2)])

    __rmul__ = __mul__


def value_path(theta, model, horizon, gamma):
    values = [None] * horizon + [list(model["terminal"])]
    z_values = [None] * horizon
    for t in reversed(range(horizon)):
        current, continuations = [], []
        for s in range(2):
            probabilities = [(ONE - theta[s]) * F(1, 2), (ONE + theta[s]) * F(1, 2)]
            reward = sum(probabilities[a] * model["reward"][s][a] for a in range(2))
            z = sum(probabilities[a] * model["transition"][s][a][n] * values[t + 1][n]
                    for a in range(2) for n in range(2))
            current.append(reward + BETA * z + gamma * z * z)
            continuations.append(z)
        values[t], z_values[t] = current, continuations
    objective = sum(model["initial"][s] * values[0][s] for s in range(2))
    return objective, values, z_values


def sensitivity(theta, model, horizon, gamma):
    objective, values, zs = value_path(theta, model, horizon, gamma)
    gradients = [None] * horizon + [[[ZERO, ZERO], [ZERO, ZERO]]]
    locals_, factors = [None] * horizon, [None] * horizon
    for t in reversed(range(horizon)):
        g, local, k_row = [], [], []
        for s in range(2):
            pi = [(ONE - theta[s]) / 2, (ONE + theta[s]) / 2]
            k = BETA + 2 * gamma * zs[t][s]
            action_difference = sum((model["transition"][s][1][n] - model["transition"][s][0][n])
                                    * values[t + 1][n] for n in range(2))
            b = (model["reward"][s][1] - model["reward"][s][0] + k * action_difference) / 2
            local.append([b if j == s else ZERO for j in range(2)])
            g.append([local[-1][j] + k * sum(pi[a] * model["transition"][s][a][n]
                      * gradients[t + 1][n][j] for a in range(2) for n in range(2)) for j in range(2)])
            k_row.append(k)
        gradients[t], locals_[t], factors[t] = g, local, k_row
    gradient = [sum(model["initial"][s] * gradients[0][s][j] for s in range(2)) for j in range(2)]
    return {"objective": objective, "values": values, "z": zs, "gradients": gradients,
            "gradient": gradient, "local": locals_, "factors": factors}


def max_component(rows):
    return max(abs(v) for row in rows for v in row)


def errors(model, estimated):
    return {"transition": max(sum(abs(model["transition"][s][a][n] - estimated["transition"][s][a][n])
                                    for n in range(2)) for s in range(2) for a in range(2)),
            "reward": max(abs(model["reward"][s][a] - estimated["reward"][s][a]) for s in range(2) for a in range(2)),
            "terminal": max(abs(model["terminal"][s] - estimated["terminal"][s]) for s in range(2)),
            "initial": sum(abs(model["initial"][s] - estimated["initial"][s]) for s in range(2))}


def bounds(horizon, gamma, error):
    value = [ZERO] * horizon + [error["terminal"]]
    magnitude, gradient, hessian = [[ZERO] * (horizon + 1) for _ in range(3)]
    for t in reversed(range(horizon)):
        z_error = value[t + 1] + error["transition"] * VMAX
        value[t] = error["reward"] + KAPPA * z_error
        magnitude[t] = R + KAPPA * VMAX + KAPPA * magnitude[t + 1]
        local_error = error["reward"] + (KAPPA + 2 * abs(gamma) * VMAX) * z_error
        gradient[t] = local_error + KAPPA * gradient[t + 1] + (
            2 * abs(gamma) * z_error + KAPPA * error["transition"]) * magnitude[t + 1]
        hessian[t] = 2 * abs(gamma) * (VMAX + magnitude[t + 1]) ** 2 + KAPPA * (2 * magnitude[t + 1] + hessian[t + 1])
    return value, magnitude, gradient, hessian, gradient[0] + error["initial"] * magnitude[0]


def base_model():
    p = [[F(1, 5), F(4, 5)], [F(13, 20), F(7, 20)]]
    return {"transition": [[[v, 1 - v] for v in row] for row in p],
            "reward": [[F(-1, 10), F(3, 20)], [F(1, 20), F(-1, 5)]],
            "terminal": [F(1, 10), F(-1, 20)], "initial": [F(2, 5), F(3, 5)]}


def perturb(model, variant):
    dp, dr, dt, dm = variant
    return {"transition": [[[p[0] + (-1 if (s + a) % 2 else 1) * dp,
                              p[1] - (-1 if (s + a) % 2 else 1) * dp]
                             for a, p in enumerate(row)] for s, row in enumerate(model["transition"])],
            "reward": [[max(-R, min(R, r + (-1 if (s + a) % 2 else 1) * dr))
                        for a, r in enumerate(row)] for s, row in enumerate(model["reward"])],
            "terminal": [model["terminal"][0] + dt, model["terminal"][1] - dt],
            "initial": [model["initial"][0] + dm, model["initial"][1] - dm]}


def valid(model):
    for row in model["transition"]:
        for p in row:
            assert sum(p) == 1 and all(0 <= v <= 1 for v in p)
    assert sum(model["initial"]) == 1 and all(0 <= v <= 1 for v in model["initial"])
    assert max_component(model["reward"]) <= R and max(map(abs, model["terminal"])) <= R


def negative_controls():
    def flat(transition, terminal, initial=(F(1, 2), F(1, 2))):
        return {"transition": [[[transition, 1 - transition] for _ in range(2)] for _ in range(2)],
                "reward": [[-R, R], [-R, R]], "terminal": list(terminal), "initial": list(initial)}
    theta = (ZERO, ZERO)
    a, b = base_model(), base_model()
    a["reward"] = b["reward"] = [[ZERO, ZERO], [ZERO, ZERO]]
    a["terminal"], b["terminal"] = [R, -R], [R / 2, -R / 2]
    terminal = max(abs(x - y) for x, y in zip(sensitivity(theta, a, 1, ZERO)["gradient"], sensitivity(theta, b, 1, ZERO)["gradient"]))
    assert terminal > 0 and errors(a, b)["reward"] == 0
    a, b = flat(F(1, 2), (ZERO, ZERO)), flat(F(1, 2), (F(1, 10), F(1, 10)))
    sa, sb = sensitivity(theta, a, 2, F(3, 20)), sensitivity(theta, b, 2, F(3, 20))
    assert sa["local"] == sb["local"] and sa["gradients"][1] == sb["gradients"][1]
    assert sa["factors"][0] != sb["factors"][0]
    k_gap = max(abs(x - y) for x, y in zip(sa["gradient"], sb["gradient"]))
    assert k_gap > 0
    a, b = flat(F(1, 2), (ZERO, ZERO)), flat(F(3, 5), (ZERO, ZERO))
    sa, sb = sensitivity(theta, a, 2, ZERO), sensitivity(theta, b, 2, ZERO)
    assert sa["local"] == sb["local"] and sa["factors"] == sb["factors"] and sa["gradients"][1] == sb["gradients"][1]
    transition_gap = max(abs(x - y) for x, y in zip(sa["gradient"], sb["gradient"]))
    assert transition_gap > 0
    a, b = flat(F(1, 2), (ZERO, ZERO)), flat(F(1, 2), (ZERO, ZERO), (F(7, 10), F(3, 10)))
    a["reward"][1] = b["reward"][1] = [ZERO, ZERO]
    sa, sb = sensitivity(theta, a, 1, ZERO), sensitivity(theta, b, 1, ZERO)
    assert sa["gradients"] == sb["gradients"]
    initial_gap = max(abs(x - y) for x, y in zip(sa["gradient"], sb["gradient"]))
    assert initial_gap > 0
    return {"terminal_omission": str(terminal), "factor_propagation_omission": str(k_gap),
            "transition_propagation_omission": str(transition_gap), "initial_distribution_omission": str(initial_gap)}


def main(destination):
    started = time.perf_counter()
    variants = [(ZERO, ZERO, ZERO, ZERO), (F(1, 20), ZERO, ZERO, ZERO),
                (ZERO, F(1, 40), ZERO, ZERO), (ZERO, ZERO, F(1, 20), ZERO),
                (ZERO, ZERO, ZERO, F(1, 10)), (F(1, 20), F(1, 40), F(1, 20), F(1, 10))]
    records, steps, projected, zero_steps, positive_lower = [], 0, 0, 0, 0
    for horizon, theta, gamma, variant in itertools.product(
            (1, 2, 4), ((ZERO, ZERO), (F(1, 5), F(-3, 10)), (BOUND, -BOUND)),
            (F(-3, 20), ZERO, F(3, 20)), variants):
        model = base_model(); estimated = perturb(model, variant)
        valid(model); valid(estimated)
        actual, prediction = sensitivity(theta, model, horizon, gamma), sensitivity(theta, estimated, horizon, gamma)
        vb, ab, eb, hb, ej = bounds(horizon, gamma, errors(model, estimated))
        for m, reference in ((model, actual), (estimated, prediction)):
            jets = [Jet(theta[i], [ONE if i == j else ZERO for j in range(2)]) for i in range(2)]
            jvalue, jpath, _ = value_path(jets, m, horizon, gamma)
            assert jvalue.value == reference["objective"] and jvalue.gradient == reference["gradient"]
            for t in range(horizon):
                for s in range(2):
                    assert jpath[t][s].value == reference["values"][t][s]
                    assert jpath[t][s].gradient == reference["gradients"][t][s]
                    assert max_component(jpath[t][s].hessian) <= hb[t]
                    assert abs(reference["values"][t][s]) <= VMAX
                    assert max(map(abs, reference["gradients"][t][s])) <= ab[t]
        for t in range(horizon + 1):
            assert max(abs(actual["values"][t][s] - prediction["values"][t][s]) for s in range(2)) <= vb[t]
            assert max(abs(actual["gradients"][t][s][j] - prediction["gradients"][t][s][j]) for s in range(2) for j in range(2)) <= eb[t]
        gradient_error = max(abs(actual["gradient"][i] - prediction["gradient"][i]) for i in range(2))
        assert gradient_error <= ej
        for requested in itertools.product((F(-1, 64), ZERO, F(1, 64)), repeat=2):
            if requested == (ZERO, ZERO):
                continue
            next_theta = tuple(max(-BOUND, min(BOUND, theta[i] + requested[i])) for i in range(2))
            delta = tuple(next_theta[i] - theta[i] for i in range(2))
            projected += delta != requested; zero_steps += delta == (ZERO, ZERO); steps += 1
            estimated_dot = sum(prediction["gradient"][i] * delta[i] for i in range(2))
            direction_lower = estimated_dot - ej * sum(map(abs, delta))
            true_dot = sum(actual["gradient"][i] * delta[i] for i in range(2))
            assert true_dot >= direction_lower
            gain = value_path(next_theta, model, horizon, gamma)[0] - actual["objective"]
            finite_lower = direction_lower - hb[0] * sum(d * d for d in delta)
            assert gain >= finite_lower
            positive_lower += finite_lower > 0
        records.append({"horizon": horizon, "theta": list(map(str, theta)), "gamma": str(gamma),
                        "variant": list(map(str, variant)), "gradient_error": str(gradient_error),
                        "gradient_error_bound": str(ej), "hessian_component_bound": str(hb[0])})
    assert len(records) == 162 and steps == 1296
    result = {"schema": "hepta.cell.estimated-model-credit.exact.v1", "passed": True,
              "model_comparisons": len(records), "independent_second_order_jet_comparisons": 2 * len(records),
              "requested_actual_step_pairs": steps, "projected_pairs": projected, "zero_actual_steps": zero_steps,
              "strictly_positive_finite_gain_lower_bounds": positive_lower, "omission_negative_controls": negative_controls(),
              "cases": records, "training_runs": 0, "native_calls": 0, "statistical_coverage_experiment": False,
              "elapsed_seconds": time.perf_counter() - started,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with destination.open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True); out.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "cases"}, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
