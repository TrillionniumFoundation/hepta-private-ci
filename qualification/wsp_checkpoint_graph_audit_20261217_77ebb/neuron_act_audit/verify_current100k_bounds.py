"""Verify algebra from published Current100k empirical summary, not raw tensors."""

from decimal import Decimal as D
import json
from pathlib import Path

SIGMA_Y = D("23.265109")
SIGMA_P_UPPER = D("0.354269")
MEDIAN_MAE = D("16.167994")
DISPLAY_HALF_ULP = D("0.0000005")
NOMINAL_RADIUS = D("0.1")
CODE_TOLERATED_RADIUS = D("0.100001")


def result():
    rmse = max(D(0), SIGMA_Y - SIGMA_P_UPPER)
    mae = max(D(0), MEDIAN_MAE - SIGMA_P_UPPER)
    assert rmse == D("22.910840")
    assert mae == D("15.813725")
    # Interpret printed six-decimal numbers only as rounded numerical summaries.
    sigma_y_lo = SIGMA_Y - DISPLAY_HALF_ULP
    sigma_p_hi = SIGMA_P_UPPER + DISPLAY_HALF_ULP
    median_mae_lo = MEDIAN_MAE - DISPLAY_HALF_ULP
    tolerant_sigma_p_hi = sigma_p_hi * CODE_TOLERATED_RADIUS / NOMINAL_RADIUS
    return {
        "schema": "hepta.current100k.empirical-affine-bound-audit.v1",
        "source_commit": "ffec655e69c610e0c4af41c00e3565e84edeb940",
        "source_path": "research/weight_edit/RESULTS.md",
        "source_blob": "f2d92413b35c98c40646c55ce5991133eea6809f",
        "raw_checkpoint_or_features_read": False,
        "evidence": "Independent algebra on published 54-row development summaries",
        "rows": 54,
        "std_denominator": "n, not n-1",
        "predictions": "raw USD = 100 * (X w + b)",
        "nominal_weight_norm_radius": str(NOMINAL_RADIUS),
        "joint_parameter_bound_implies_weight_bound": True,
        "bias_relaxed_to_arbitrary_real": True,
        "nominal_rmse_lower_from_displayed_values": str(rmse),
        "nominal_mae_lower_from_displayed_values": str(mae),
        "rounded_summary_only_conservative_rmse": str(sigma_y_lo-sigma_p_hi),
        "rounded_summary_only_conservative_mae": str(median_mae_lo-sigma_p_hi),
        "code_norm_acceptance_radius": str(CODE_TOLERATED_RADIUS),
        "rounded_summary_and_norm_tolerance_rmse": str(sigma_y_lo-tolerant_sigma_p_hi),
        "rounded_summary_and_norm_tolerance_mae": str(median_mae_lo-tolerant_sigma_p_hi),
        "fp32_accumulation_error_enclosed": False,
        "raw_bytes_geometric_bound_recomputed": False,
        "future_distribution_claim": False,
        "predictability_claim": False,
        "meaning": "Head-only methods share a restrictive empirical function class; the bound is not tight and does not establish optimality or uninformative inputs.",
    }


if __name__ == "__main__":
    output = Path(__file__).with_name("current100k_bound_results.json")
    with output.open("x") as f:
        json.dump(result(), f, indent=2)
        f.write("\n")
    print(output)
