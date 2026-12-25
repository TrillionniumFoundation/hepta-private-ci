"""Exact synthetic arithmetic review; no data download, fitting on real data, or scoring."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

Q = 1 << 24
PREVIOUS_PROTOCOL = "a1c31b96fded7f76ede5733a7cf32c5ff96299fc2a9a1e446eab07b2435d5c59"


def nearest_even(value):
    whole, rem = divmod(value.numerator, value.denominator)
    return whole + int(2 * rem > value.denominator or
                       (2 * rem == value.denominator and whole % 2))


def affine_q(weight, bias, feature):
    return nearest_even(F(weight * feature + bias * Q, Q))


def weighted_loss_identity():
    rows = [(F(3), F(1), F(2), F(1, 4)), (F(-2), F(0), F(1, 2), F(-1))]
    scale = F(3)
    transformed = sum((b / scale) ** 2 * ((y - a) / b - f) ** 2 for y, a, b, f in rows)
    physical = sum(((y - a - b * f) / scale) ** 2 for y, a, b, f in rows)
    assert transformed == physical == F(1, 2)
    return {"weighted_data_term": str(transformed), "source_unit_data_term": str(physical),
            "claim": "data term identity only; not a model-class or penalty equivalence"}


def ema_step(mean, variance, value, alpha):
    difference = value - mean
    return mean + alpha * difference, (1 - alpha) * (variance + alpha * difference ** 2)


def adaptive_class_counterexample():
    states = []
    for older in (F(99), F(101)):
        mean, variance = F(100), F(1, 4)
        for observed in (older, F(100)):
            mean, variance = ema_step(mean, variance, observed, F(1, 2))
        assert variance == F(1, 4)
        feature = (F(100) - mean) / (4 * F(1, 2))
        assert abs(feature) <= 1
        states.append({"older_input_outside_window": str(older), "recent_raw_window": ["100", "100"],
                       "preprediction_mean": str(mean), "preprediction_variance": str(variance),
                       "current_normalized_feature": str(feature), "zero_head_prediction": str(mean)})
    assert states[0]["recent_raw_window"] == states[1]["recent_raw_window"]
    assert states[0]["zero_head_prediction"] != states[1]["zero_head_prediction"]
    return {"alpha": "1/2", "explicit_window_points": 2, "states": states,
            "static_design_equal": True, "adaptive_predictions_differ": True,
            "scope": "minimal rational EMA example, not the protocol's 24-hour alpha; general proof is in the protocol"}


def regularization_geometry():
    x, y = [F(-1, 4), F(1, 4)], [F(-1), F(1)]
    assert sum(x) == sum(y) == 0  # The unpenalized intercept is exactly zero.
    slope = lambda values, penalty: sum(a * b for a, b in zip(values, y)) / (sum(a * a for a in values) + penalty)
    old = slope(x, F(1)); doubled = [2 * a for a in x]
    unchanged_penalty = slope(doubled, F(1)); transported_penalty = slope(doubled, F(4))
    assert old == F(4, 9) and unchanged_penalty == F(2, 3) and transported_penalty == F(2, 9)
    assert old * x[1] == transported_penalty * doubled[1] == F(1, 9)
    assert unchanged_penalty * doubled[1] == F(1, 3)
    return {"raw_features": list(map(str, x)), "targets": list(map(str, y)), "intercept": "0",
            "old_slope": str(old), "rescaled_slope_same_lambda": str(unchanged_penalty),
            "rescaled_slope_transported_penalty": str(transported_penalty),
            "positive_row_prediction_old": "1/9", "positive_row_prediction_same_lambda": "1/3",
            "positive_row_prediction_transported_penalty": "1/9",
            "claim": "same unconstrained affine family does not imply same ridge solution"}


def persistence_boundaries():
    a, b, feature = F(3), F(2), F(1, 8)
    current = a + 4 * b * feature
    residual_w, bias = F(1, 2), F(1, 4)
    residual = current + b * (residual_w * feature + bias)
    absolute = a + b * ((residual_w + 4) * feature + bias)
    assert residual == absolute == F(37, 8)
    # A one-feature family: intercepts cancel in the endpoint difference.
    residual_box_weight = 8; transported_weight = residual_box_weight + 4
    assert transported_weight > 8 and 2 * transported_weight > 2 * 8
    ties = []
    for feature_q in (-1, 1):
        r = affine_q(Q // 2, 0, feature_q)
        p = affine_q(Q // 2 + 4 * Q, 0, feature_q)
        assert p - r == 4 * feature_q
        ties.append({"feature_q24": feature_q, "residual_q24": r, "absolute_q24": p})
    # No input clipping, but the raw persistence bypass retains a half-grid residue.
    raw_current, offset, output_scale = F(100), F(100) - F(2, Q), F(1)
    raw_feature = (raw_current - offset) / (4 * output_scale)
    feature_q = nearest_even(raw_feature * Q)
    assert raw_feature == F(1, 2 * Q) and feature_q == 0
    residual_q = affine_q(0, 0, feature_q)
    absolute_q = affine_q(4 * Q, 0, feature_q)
    restored_residual = raw_current + output_scale * F(residual_q, Q)
    restored_absolute = offset + output_scale * F(absolute_q, Q)
    difference = restored_residual - restored_absolute
    assert difference == 2 * output_scale / Q
    return {"ideal_unclipped_pair": {"prediction": str(residual), "equal": True, "bias_unpenalized": True},
            "box_counterexample": {"residual_weight": residual_box_weight, "mapped_absolute_weight": transported_weight,
                                   "residual_endpoint_difference": 24, "absolute_box_max_endpoint_difference": 16,
                                   "scope": "one-feature family; not a rank claim for the full protocol"},
            "q24_even_integer_translation": ties,
            "raw_bypass_quantization_counterexample": {"raw_current": str(raw_current), "offset": str(offset),
                "input_before_quantization": str(raw_feature), "input_q24": feature_q,
                "residual_restored": str(restored_residual), "absolute_restored": str(restored_absolute),
                "difference": str(difference), "bound_2b_over_Q": str(2 * output_scale / Q),
                "input_clipping": False, "coefficients_within_box": True}}


def main(output):
    here = Path(__file__).resolve().parent
    result = {"schema": "hepta.pred-protocol-math-review.v1", "arithmetic": "Python Fraction and integers",
              "scope": "four deterministic synthetic mathematical checks; no real data, training run or final scoring",
              "protocol_sha256_before_revision": PREVIOUS_PROTOCOL,
              "protocol_sha256_reviewed": hashlib.sha256((here / "NEXT_PRED_PROTOCOL_ZH.md").read_bytes()).hexdigest(),
              "program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "weighted_loss_identity": weighted_loss_identity(), "adaptive_model_class": adaptive_class_counterexample(),
              "ridge_geometry": regularization_geometry(), "persistence_boundaries": persistence_boundaries(),
              "verified": True}
    Path(output).write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"output": str(output), "verified": True, "scope": result["scope"]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
