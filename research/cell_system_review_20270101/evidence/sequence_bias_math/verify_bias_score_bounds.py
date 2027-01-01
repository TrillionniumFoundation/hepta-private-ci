#!/usr/bin/env python3
"""Exact-rational proof checks; not Rust/HIA/provider or owner execution."""
import argparse
import hashlib
import json
from fractions import Fraction
from math import isqrt
from pathlib import Path

Q, B = 1 << 24, 8 << 24
BASE = "079a89e8b0dc18b7b3ac67614453c6badc859322"
U128_MAX = (1 << 128) - 1
SOURCES = {
    "codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs":
        ("worktree", "33efe070bfead36aa45d4d27392e9fb71ec305a798298c4e02b0ca64c56e0f49"),
    "codex-rs/hepta-plasticity/src/parameter_v2.rs":
        ("worktree", "471c1d6d7137c1ba3c9a9d750b7402e211a3acf50ac9d03e5c6b8f476ca0dd77"),
    "codex-rs/hepta-plasticity/src/types.rs":
        ("worktree", "5a88896813b7253fb763990ea8fc560e3649c46c1c1aef0c1d15d80bc68cc6c0"),
    "codex-rs/hepta-infer-core/src/sequence_feature_v3.rs":
        ("git-pinned", "47f4b4a7306da26721ab9746eff3c3c8d19dcb47f5b98667e3cc3a592698b1b7"),
    "codex-rs/hepta-types/src/fixed.rs":
        ("git-pinned", "f779edacd5aea64356628e9bb23d51ae13b0f163f0e1b211044b3a37a20cb3bc"),
}


def clamp(v):
    return min(B, max(-B, v))


def translated_round(total, count, delta):
    q, r = divmod(total, count)  # Euclidean quotient, including negative totals.
    correction = (q + delta) % 2 - q % 2 if 2 * r == count else 0
    return round(Fraction(total, count)) + delta + correction


def score_reference(rows, weights, bias, attention="causal", mask=None):
    """Declarative rational reference; all small fixtures use Text coordinates."""
    width = len(weights[0])
    assert 1 <= len(rows) <= 256 and 1 <= width <= 512
    assert len(weights) == 4 and all(len(w) == width for w in weights)
    assert all(-Q <= w <= Q for vector in weights for w in vector)
    assert -B <= bias <= B
    assert all(len(row) == width and all(-B <= x <= B for x in row) for row in rows)
    mask = [1] * len(rows) if mask is None else mask
    assert len(mask) == len(rows) and all(m in (0, 1) for m in mask) and 1 in mask
    assert all(m or all(x == 0 for x in row) for m, row in zip(mask, rows))
    active = [i for i, m in enumerate(mask) if m]
    projected = {
        i: [clamp(round(sum((Fraction(w * x, Q) for w, x in zip(vector, rows[i])),
                           Fraction(0)))) for vector in weights]
        for i in active
    }
    pair_weights = {
        (t, s): Q + min(Q, max(-Q, round(Fraction(projected[t][0] * projected[s][1], Q))))
        for t in active for s in active if attention == "bidirectional" or s <= t
    }
    relation, a, normalizers = [], [], []
    for t in active:
        mass = sum(w for (target, _), w in pair_weights.items() if target == t)
        numerator = sum(w * projected[s][2] for (target, s), w in pair_weights.items() if target == t)
        rel = round(Fraction(numerator, mass)) if mass else 0
        relation.append(rel)
        normalizers.append(mass)
        a.append(int(Fraction(rel + projected[t][3], 2)))  # toward zero, not //.
    raw = [x + bias for x in a]
    contributions = [clamp(x) for x in raw]
    total = sum(contributions)
    result = round(Fraction(total, len(active)))
    assert -B <= result <= B
    return {"score_q24": result, "active_rows": len(active), "attention_pairs": len(pair_weights),
            "projected_qkv_local": [projected[i] for i in active], "normalizers": normalizers,
            "relation_q24": relation, "a_q24": a, "row_raw_q24": raw,
            "row_clamped_q24": contributions, "total_q24": total}


def norm_and_materialization(weights, bias, raw_delta):
    n24 = sum(x * x for vector in weights for x in vector) + bias * bias
    d32 = n24 * 256**2
    squared = raw_delta * raw_delta
    left, per_right, global_right = squared * 10**12, d32 * 5000**2, d32 * 2500**2
    fits = max(squared, left, per_right, global_right) <= U128_MAX
    exact = raw_delta % 256 == 0
    delta24 = raw_delta // 256 if exact else None
    return {"baseline_squared_raw_q48": n24, "baseline_squared_raw_q64": d32,
            "whole_head_parameter_count": sum(map(len, weights)) + 1,
            "delta_raw_q32": raw_delta, "delta_raw_q24": delta24,
            "exactly_representable": exact,
            "new_bias_in_domain": delta24 is not None and -B <= bias + delta24 <= B,
            "nonzero_update": raw_delta != 0, "norm_checked_products_fit_u128": fits,
            "norm_result": ("ZeroDenominator" if not n24 else "Arithmetic" if not fits else
                            "Within" if left <= per_right and left <= global_right else "Exceeded"),
            "integer_norm_delta_limit": isqrt(n24) // 400 if n24 else 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identities = {}
    for name, (mode, expected) in SOURCES.items():
        raw = (args.repo / name).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert actual == expected, (name, actual, expected)
        identities[name] = {"read_mode": "frozen-source-tree", "original_read_mode": mode, "sha256": actual}
    design_sha = hashlib.sha256(args.design.read_bytes()).hexdigest()
    assert design_sha == "8895c47cebd58600bca4ae7d2011535f68b1ebff467e704f52b23201c2c2ba47"
    local_only = lambda local: [[0] * len(local), [0] * len(local), [0] * len(local), local]
    fixtures = [
        ("half_tie_odd_delta_moves_two", [[0], [2]], local_only([Q]), 0, 1, "causal", None, (0, 2)),
        ("half_tie_odd_delta_moves_zero", [[0], [2]], local_only([Q]), 1, 1, "causal", None, (2, 2)),
        ("half_tie_negative_delta_moves_minus_two", [[0], [2]], local_only([Q]), 1, -1, "causal", None, (2, 0)),
        ("half_tie_even_delta_exact", [[0], [2]], local_only([Q]), 0, 2, "causal", None, (0, 2)),
        ("odd_active_count_masked_bidirectional", [[0], [0], [2], [4]], local_only([Q]), 0, 1, "bidirectional", [1, 0, 1, 1], (1, 2)),
        ("row_clamp_despite_predicted_score_in_range", [[4], [-4]], local_only([Q]), B - 2, 2, "causal", None, (B - 2, B - 1)),
        ("negative_half_mix_truncates_toward_zero", [[-1]], local_only([Q]), 0, 1, "causal", None, (0, 1)),
        ("zero_attention_normalizer", [[Q]], [[Q], [-Q], [Q], [0]], 0, 1, "causal", None, (0, 1)),
        ("upstream_projection_clamp_preserves_bias_invariance", [[B, B]], local_only([Q, Q]), 0, 1, "causal", None, (B // 2, B // 2 + 1)),
        ("dot_rounds_after_full_sum", [[1, 1, 1, 1]], local_only([Q // 2] * 4), 0, 1, "causal", None, (1, 2)),
    ]
    scores = []
    for name, rows, weights, bias, delta, attention, mask, expected in fixtures:
        before = score_reference(rows, weights, bias, attention, mask)
        after = score_reference(rows, weights, bias + delta, attention, mask)
        assert (before["score_q24"], after["score_q24"]) == expected, name
        assert before["a_q24"] == after["a_q24"], name
        assert before["normalizers"] == after["normalizers"], name
        assert before["attention_pairs"] == after["attention_pairs"], name
        n = before["active_rows"]
        row_delta_sum = sum(y - x for x, y in zip(before["row_clamped_q24"], after["row_clamped_q24"]))
        assert after["score_q24"] == round(Fraction(before["total_q24"] + row_delta_sum, n))
        no_clip = all(-B <= v <= B for state in (before, after) for v in state["row_raw_q24"])
        if no_clip:
            assert after["score_q24"] == translated_round(before["total_q24"], n, delta)
        change = after["score_q24"] - before["score_q24"]
        assert change * delta >= 0
        assert abs(change) <= abs(delta) + (abs(delta) % 2 if n % 2 == 0 else 0)
        norm = norm_and_materialization(weights, bias, 256 * delta)
        assert norm["norm_result"] == "Within"
        assert norm["exactly_representable"] and norm["new_bias_in_domain"]
        scores.append({"id": name, "features_q24": rows, "weights_q24": weights,
                       "attention": attention, "mask": mask or [1] * len(rows),
                       "baseline_bias_q24": bias, "delta_q24": delta,
                       "before": before, "after": after, "actual_score_change_q24": change,
                       "naive_translation_holds": change == delta,
                       "both_row_endpoints_unclipped": no_clip,
                       "naive_translated_score_in_range": -B <= before["score_q24"] + delta <= B,
                       "norm": norm})
    norm_fixtures = [
        ("norm_allows_nonrepresentable_grid_step", local_only([2]), 0, 1, "Within", False, False),
        ("negative_nonrepresentable_grid_step", local_only([Q]), 0, -255, "Within", False, False),
        ("zero_delta_is_not_update", local_only([Q]), 0, 0, "Within", True, True),
        ("norm_just_below_one_q24_step", local_only([399]), 0, 256, "Exceeded", True, True),
        ("norm_exact_one_q24_step_boundary", local_only([400]), 0, 256, "Within", True, True),
        ("zero_whole_head_denominator", local_only([0]), 0, 256, "ZeroDenominator", True, True),
        ("norm_passes_but_final_bias_out_of_range", local_only([0]), B, 256, "Within", True, False),
        ("i64_min_divisible_but_rejected", local_only([Q]), 0, -(1 << 63), "Arithmetic", True, False),
    ]
    norms = []
    for name, weights, bias, delta, expected_norm, exact, in_range in norm_fixtures:
        result = norm_and_materialization(weights, bias, delta)
        assert (result["norm_result"], result["exactly_representable"], result["new_bias_in_domain"]) == (expected_norm, exact, in_range)
        norms.append({"id": name, "weights_q24": weights, "baseline_bias_q24": bias, **result})
    nmax = (4 * 512 + 64) * Q * Q
    bounds = {"dot_sum_abs_max": 512 * Q * B, "weighted_sum_abs_max": 256 * 2 * Q * B,
              "weight_total_max": 256 * 2 * Q, "score_total_abs_max": 256 * B,
              "whole_head_norm_raw_q48_max": nmax, "whole_head_norm_raw_q64_max": nmax * 256**2,
              "valid_endpoint_delta_raw_q32_abs_max": 2 * B * 256,
              "valid_endpoint_norm_left_max": (2 * B * 256)**2 * 10**12,
              "baseline_norm_per_layer_right_max": nmax * 256**2 * 5000**2,
              "global_norm_delta_q24_max_over_all_legal_heads": isqrt(nmax) // 400}
    assert bounds["dot_sum_abs_max"] == bounds["weighted_sum_abs_max"] == 1 << 60
    assert max(bounds["valid_endpoint_norm_left_max"], bounds["baseline_norm_per_layer_right_max"]) <= U128_MAX
    result = {"status": "pass",
              "scope": "exact-rational proof boundary checks only; no Rust/HIA/provider/publication execution",
              "baseline_git_commit": BASE, "source_identities": identities, "design_sha256": design_sha,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "score_fixture_count": len(scores), "norm_materialization_fixture_count": len(norms),
              "score_fixtures": scores, "norm_materialization_fixtures": norms,
              "analytic_capacity_checks": bounds}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "pass", "score_fixtures": len(scores), "norm_materialization_fixtures": len(norms),
                      "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
