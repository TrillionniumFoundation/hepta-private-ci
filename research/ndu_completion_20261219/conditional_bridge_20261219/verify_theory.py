"""Independent finite checks of the conditional-bridge formulas.

Uses no natural-language data, learned model, or training implementation.
Run from any directory; the result is written beside this source.
"""

import hashlib
import json
import math
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter


def exact_tree_check():
    prior = {
        (): {"A": F(1, 2), "B": F(1, 2)},
        ("A",): {"a": F(9, 10), "x": F(1, 10)},
        ("B",): {"b": F(1, 10), "x": F(9, 10)},
    }
    accepted = {("A", "a"), ("B", "b")}
    h = {}

    def backward(prefix):
        h[prefix] = (
            sum(p * backward(prefix + (a,)) for a, p in prior[prefix].items())
            if prefix in prior else F(prefix in accepted)
        )
        return h[prefix]

    backward(())

    def law(prefix=(), mass=F(1), mode="bridge"):
        if prefix not in prior:
            return {prefix: mass}
        weights = {
            a: p * (h[prefix + (a,)] if mode == "bridge" else 1)
            for a, p in prior[prefix].items() if h[prefix + (a,)] > 0
        }
        total = sum(weights.values())
        result = {}
        for a, weight in weights.items():
            result.update(law(prefix + (a,), mass * weight / total, mode))
        return result

    bridge, local = law(), law(mode="local")
    expected = {("A", "a"): F(9, 10), ("B", "b"): F(1, 10)}
    assert bridge == expected
    assert local == {key: F(1, 2) for key in accepted}
    tv = sum(abs(bridge[key] - local[key]) for key in accepted) / 2
    assert tv == F(2, 5)
    atoms = {key: prior[()][key[0]] * prior[key[:1]][key[1]] for key in accepted}
    for key in accepted:
        assert bridge[key] == atoms[key] / h[()]
    kl_to_base = sum(float(q) * math.log(float(q / atoms[key])) for key, q in local.items())
    kl_to_bridge = sum(float(q) * math.log(float(q / bridge[key])) for key, q in local.items())
    assert abs(kl_to_base - kl_to_bridge + math.log(float(h[()]))) < 1e-14
    return {
        "valid_probability": str(h[()]),
        "exact_conditioned_law": {"".join(k): str(v) for k, v in bridge.items()},
        "local_filter_law": {"".join(k): str(v) for k, v in local.items()},
        "path_tv": str(tv),
        "kl_identity_absolute_error": abs(kl_to_base - kl_to_bridge + math.log(float(h[()]))),
    }


def sharp_tv_check():
    q = [F(2, 3), F(1, 3)]
    h, estimate = [F(1, 4)] * 2, [F(1, 8), F(1, 2)]
    ratio = [estimate[i] / h[i] for i in range(2)]
    weights = [q[i] * ratio[i] for i in range(2)]
    approximate = [v / sum(weights) for v in weights]
    tv = sum(abs(a - b) for a, b in zip(q, approximate)) / 2
    omega = math.log(float(max(ratio) / min(ratio)))
    assert approximate == [F(1, 3), F(2, 3)]
    assert tv == F(1, 3)
    assert abs(float(tv) - math.tanh(omega / 4)) < 1e-15
    return {"approximate_law": list(map(str, approximate)), "exact_tv": str(tv), "bound": math.tanh(omega / 4)}


def loss_and_gradient(theta, rho, rewards):
    probability_a = 1 / (1 + math.exp(-theta))
    legal_atoms = [probability_a * 0.9, (1 - probability_a) * 0.1]
    scores = [1 - probability_a, -probability_a]
    h = sum(legal_atoms)
    weighted = [p * math.exp(-rho * r) for p, r in zip(legal_atoms, rewards)]
    z = sum(weighted)
    score_valid = sum(p * s for p, s in zip(legal_atoms, scores)) / h
    score_risk = sum(p * s for p, s in zip(weighted, scores)) / z
    return math.log(z / h) / rho, (score_risk - score_valid) / rho, -score_risk / rho


def gradient_check():
    rows = []
    step = 1e-6
    for theta in [-2.0, -0.25, 0.4, 2.0]:
        for rho in [0.25, 1.0, 4.0]:
            for rewards in [(0.0, 1.0), (1.0, 0.0), (0.3, 0.3)]:
                value, analytic, _ = loss_and_gradient(theta, rho, rewards)
                finite_difference = (
                    loss_and_gradient(theta + step, rho, rewards)[0]
                    - loss_and_gradient(theta - step, rho, rewards)[0]
                ) / (2 * step)
                error = abs(analytic - finite_difference)
                assert error < 1e-8
                if rewards[0] == rewards[1]:
                    assert abs(analytic) < 1e-14
                    assert abs(value + rewards[0]) < 1e-14
                rows.append({"theta": theta, "rho": rho, "rewards": rewards, "analytic_loss_gradient": analytic, "finite_difference": finite_difference, "error": error})
    _, full, omitted = loss_and_gradient(0.0, 1.0, (0.3, 0.3))
    assert abs(full) < 1e-14 and abs(omitted + 0.4) < 1e-14
    return {"cases": len(rows), "max_absolute_error": max(r["error"] for r in rows), "constant_reward_full_gradient": full, "constant_reward_J_gradient_omitting_normalization": omitted, "rows": rows}


def main():
    start = perf_counter()
    result = {
        "schema": "hepta.ndu.conditional-bridge-theory-check.v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "natural_data_read": False,
        "model_calls": 0,
        "scope": "finite mathematical and functional checks, not generator quality evaluation",
        "conditional_tree": exact_tree_check(),
        "sharp_log_h_bound": sharp_tv_check(),
        "two_partition_gradient": gradient_check(),
    }
    result["wall_seconds"] = perf_counter() - start
    destination = Path(__file__).with_name("theory_checks.json")
    destination.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"result": str(destination), "gradient_cases": result["two_partition_gradient"]["cases"], "max_gradient_error": result["two_partition_gradient"]["max_absolute_error"], "tree_tv": result["conditional_tree"]["path_tv"], "sharp_tv": result["sharp_log_h_bound"]["exact_tv"]}))


if __name__ == "__main__":
    main()
