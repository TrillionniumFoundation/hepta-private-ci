#!/usr/bin/env python3
"""Saved-data exact calibration geometry; no model or candidate construction."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import resource
import sys
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rat(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator), "display": float(x)}


def analyze(profile, old, counts):
    pi = [F(x) for x in profile["train_prior_probs"]]
    mu = [F(x) for x in profile["mean_training_raw_probs"]]
    alpha = F(profile["model_weight"])
    assert len(pi) == len(mu) == len(counts) == 7
    assert all(0 <= x <= 1 for x in pi + mu)
    caps = [(i, pi[i] / mu[i]) for i in range(7) if mu[i] > 0]
    cap = min([F(1)] + [x for _, x in caps])
    assert 0 <= alpha <= cap
    total = lambda a: sum(pi) + a * (1 - sum(mu))
    assert min(total(F(0)), total(cap)) > 0
    # Every comparison has nonnegative slope. Its endpoint decides whether
    # any alpha in the full closed allowed interval can realize that winner.
    pairs, support, thresholds = [], [], []
    for i in range(7):
        checks, lower, bind = [], F(0), []
        impossible_constant = False
        for j in range(7):
            if i == j:
                continue
            k, delta = 1 - mu[i] + mu[j], pi[j] - pi[i]
            assert k >= 0
            strict = j < i
            lhs = cap * k
            ok = lhs > delta if strict else lhs >= delta
            checks.append(ok)
            pairs.append({"class": i, "competitor": j, "slope": rat(k),
                          "rhs": rat(delta), "strict": strict, "endpoint_pass": ok})
            if k == 0:
                impossible_constant |= not (0 > delta if strict else 0 >= delta)
            elif delta / k > lower:
                lower, bind = delta / k, [(j, strict)]
            elif delta / k == lower:
                bind.append((j, strict))
        if all(checks):
            support.append(i)
        thresholds.append({"class": i, "infimum_alpha": rat(lower),
                           "endpoint_strict": any(s for _, s in bind),
                           "binding_competitors": [j for j, _ in bind],
                           "constant_constraint_impossible": impossible_constant})
    # Uniform outward binary64 bounds for every alpha <= cap. They retain
    # the original accepted raw/output sum gates and do not scan candidates.
    u, eta, tau = F(1, 2**53), F(1, 2**1022), F(1, 2**16)
    R = (1 + u) / (1 - tau) + eta
    gamma = 4 * u / (1 - 4 * u)
    recorded_cap = F(profile["model_weight_max"])
    assert 0 <= recorded_cap <= 1
    actual_cap = max(cap, recorded_cap)
    lower_bounds, upper_bounds = [], []
    for i in range(7):
        error = gamma * (abs(pi[i]) + actual_cap * abs(mu[i]) + actual_cap * R) + 4 * eta / (1 - 4 * u)
        low_intercept = pi[i] - actual_cap * mu[i]
        upper_component = pi[i] + actual_cap * (R - mu[i])
        assert R >= mu[i]
        lower_bounds.append(max(F(0), max(F(0), low_intercept - error) * (1 - u) / (1 + tau) - eta))
        upper_bounds.append((upper_component + error) * (1 + u) / (1 - tau) + eta)
    dominators = [[j for j in range(7) if j != i and lower_bounds[j] > upper_bounds[i]] for i in range(7)]
    outer = [i for i, xs in enumerate(dominators) if not xs]
    # The current-alpha ideal oracle is label-conditioned, not a predictor.
    c = [pi[i] - alpha * mu[i] for i in range(7)]
    S = total(alpha)
    losses, machine_checks = [], []
    assert all(x >= 0 for x in c)
    for y in range(7):
        other = [c[j] for j in range(7) if j != y]
        closed = (sum(x*x for x in other) + sum(other)**2) / S**2
        q = [(c[j] + (alpha if j == y else 0)) / S for j in range(7)]
        direct = sum((q[j] - (1 if j == y else 0))**2 for j in range(7))
        assert closed == direct
        losses.append(closed)
        machine = old["exact_machine_vertices"][y]
        assert machine["vertex"] == y
        assert all(lower_bounds[j] <= F(machine["output"][j]) <= upper_bounds[j] for j in range(7))
        max_residual = max(abs(F(machine["output"][j]) - q[j]) for j in range(7))
        # This records the observed rounding residual, not bit equivalence.
        machine_checks.append({"class": y, "ideal_oracle_loss": rat(closed),
                               "saved_machine_vertex_max_abs_residual": rat(max_residual)})
    oracle = sum(F(n)*loss for n, loss in zip(counts, losses)) / sum(counts)
    old_bound = old["mathematical_Brier_of_represented_outputs_lower_bound"]
    old_lower = F(int(old_bound["numerator"]), int(old_bound["denominator"]))
    return {"profile_id": profile["profile_id"], "adapter_sha256": profile["adapter_sha256"],
            "current_alpha": rat(alpha), "ideal_alpha_interval": [rat(F(0)), rat(cap)],
            "cap_limiting_classes": [i for i, x in caps if x == cap],
            "recorded_float_cap": profile["model_weight_max"],
            "recorded_cap_minus_exact_cap": rat(F(profile["model_weight_max"]) - cap),
            "binary64_uniform_alpha_upper_bound": rat(actual_cap),
            "S_at_zero": rat(total(F(0))), "S_at_cap": rat(total(cap)),
            "pair_inequalities": pairs, "winner_alpha_thresholds": thresholds,
            "ideal_any_alpha_winner_support": support,
            "binary64_any_alpha_possible_outer_set": outer,
            "binary64_uniform_output_intervals": [{"lower": rat(a), "upper": rat(b)} for a, b in zip(lower_bounds, upper_bounds)],
            "binary64_uniform_strict_dominators": dominators,
            "original_training_hit_upper_bound": sum(counts[i] for i in outer),
            "original_training_rows": sum(counts),
            "current_ideal_label_conditioned_oracle_Brier": rat(oracle),
            "prior_binary64_mathematical_Brier_lower_bound": rat(old_lower),
            "ideal_oracle_minus_prior_conservative_bound": rat(oracle - old_lower),
            "oracle_closed_form_checks": machine_checks}


def main():
    started, cpu = time.monotonic(), time.process_time()
    protocol_path = Path(sys.argv[1])
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    assert digest(Path(__file__).read_bytes()) == protocol["worker_sha256"]
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2*1024**2, 2*1024**2))
    docs = {}
    for name, pin in protocol["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and digest(raw) == pin["sha256"]
        docs[name] = json.loads(raw)
    manifest, geometry = docs["manifest"], docs["geometry"]
    assert geometry["passed"] is True
    profiles = {"current": manifest["price_calibration"],
                "same_rows_parent": manifest["parent_calibration_comparator"]["calibration"]}
    out = {"schema": "hepta.pocket4.calibration-alpha-envelope.v1", "passed": True,
           "protocol_sha256": digest(protocol_raw), "inputs": protocol["inputs"],
           "scope": protocol["scope"], "profiles": {},
           "counts": {"exact_alpha_caps": 2, "winner_pair_inequalities": 84,
                      "uniform_component_bounds": 14, "ideal_oracle_vertices": 14,
                      "saved_machine_vertex_residual_comparisons": 14,
                      "saved_machine_vertex_uniform_bound_checks": 98,
                      "new_model_forwards": 0, "new_optimizer": 0, "new_backwards": 0,
                      "new_candidates": 0, "changed_profile": 0}}
    for key, profile in profiles.items():
        old = geometry["calibration"][key]
        assert old["profile_id"] == profile["profile_id"]
        out["profiles"][key] = analyze(profile, old, profile["real_target_class_counts"])
    out.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started,
               maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    dest = Path(protocol["result_path"])
    with dest.open("x") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"passed": True, "result_sha256": digest(dest.read_bytes()),
                      "cpu_seconds": out["cpu_seconds"], "wall_seconds": out["wall_seconds"]}))


if __name__ == "__main__":
    main()
