"""Independent exact/100-digit reading of the three original fixed-tree EB receipts."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def transform(z):
    return z / (1 + z / 16)


def run(base):
    result_path = base / "RESULTS.json"
    assert sha(result_path) == "1aa8e565a4623e5865712cc423d1c2f89c7150f67ee359cdfb6a887b8778d179"
    result = read(result_path)
    assert result["status"] == "complete_registered_tree_gradient_qualification"
    assert len(result["completed"]) == 27 and result["complete_generator_gradient_vectors"] == 72
    assert result["all_complete_outputs"] == 3456 and result["optimizer_updates"] == 0
    lower, upper, bias = [None]*4, [None]*4, [F()]*4
    lower[3], upper[3] = F(1, 2), F(1)
    for depth in (2, 1, 0):
        lo, hi = lower[depth+1], upper[depth+1]
        lower[depth], upper[depth] = transform(lo), transform(hi)
        size = (8, 4, 4)[depth]
        lipschitz = 1 / (1 + lo/16)**2
        curvature_half = F(1, 16) / (1 + lo/16)**3
        bias[depth] = lipschitz*bias[depth+1] + curvature_half*(hi-lo)**2/(4*size)
    rows = []
    with localcontext() as context:
        context.prec = 100
        log_reference = Decimal(240).ln()
        for record in result["conditional_EB_value_certificates"]:
            mask = record["mask"]
            path = base / f"summary-mask-{mask:02d}" / "EB_VALUE_CERTIFICATE.json"
            assert sha(path) == record["certificate_sha256"]
            data = read(path)
            assert data["source_tree_count"] == 8 and data["source_tree_branching"] == [8, 4, 4]
            assert data["independent_first_level_units"] == 64 and data["per_look_alpha"] == "1/60"
            assert data["family_alpha"] == "1/20" and data["registered_looks"] == [64]
            assert data["each_tail_alpha"] == "1/120"
            assert F(data["inner_downward_bias_bound"]) == bias[1] == F(74152, 46855281)
            intervals = [tuple(map(F, row)) for row in data["first_subtree_Q64_intervals"]]
            assert len(intervals) == 64
            intervals = [(max(lo, lower[1]), min(hi, upper[1])) for lo, hi in intervals]
            assert all(lo <= hi for lo, hi in intervals)
            centers = [(lo+hi)/2 for lo, hi in intervals]
            radii = [(hi-lo)/2 for lo, hi in intervals]
            center = sum(centers)/64
            variance = sum((value-center)**2 for value in centers)/63
            numerical = sum(value*value for value in radii)
            stats = data["statistics"]
            assert F(stats["center_variance"]) == variance and F(stats["numerical_radius_square_sum"]) == numerical
            mean = [sum(pair[k] for pair in intervals)/64 for k in (0, 1)]
            assert list(map(F, stats["sample_mean_interval"])) == mean
            bound_variance, logarithm, radius = map(F, (stats["sample_variance_upper"], stats["logarithm_upper"], stats["radius_upper"]))
            width = upper[1]-lower[1]
            geometric_cap = width**2*F(64*64//4, 64*63)
            sd_reference = decimal(variance).sqrt() + decimal(numerical/63).sqrt()
            ideal_variance_upper = min(sd_reference**2, decimal(geometric_cap))
            assert decimal(bound_variance) + Decimal("1e-95") >= ideal_variance_upper
            assert decimal(logarithm) > log_reference
            assert decimal(logarithm)-log_reference < Decimal("1e-50")
            radius_reference = (2*ideal_variance_upper*log_reference/64).sqrt() + 7*decimal(width)*log_reference/(3*63)
            assert decimal(radius) + Decimal("1e-95") >= radius_reference
            mean_ci = [max(lower[1], mean[0]-radius), min(upper[1], mean[1]+radius)]
            assert list(map(F, stats["mean_interval"])) == mean_ci
            continuation = [mean_ci[0], min(upper[1], mean_ci[1]+bias[1])]
            assert list(map(F, data["continuation_mean_interval"])) == continuation
            inverse = list(map(transform, continuation))
            utility = [1/inverse[1], 1/inverse[0]]
            assert list(map(F, data["root_inverse_interval"])) == inverse
            assert list(map(F, record["root_inverse_interval"])) == inverse
            assert list(map(F, data["root_utility_interval"])) == utility
            assert list(map(F, record["root_utility_interval"])) == utility
            assert lower[0] <= inverse[0] <= inverse[1] <= upper[0]
            rows.append({"mask": mask, "certificate_sha256": sha(path), "independent_first_subtrees": 64,
                         "mean_lower_upper": list(map(float, mean)), "sample_variance_upper": float(bound_variance),
                         "EB_radius_upper": float(radius), "population_W_interval": list(map(float, inverse)),
                         "population_U_interval": list(map(float, utility)),
                         "independent_100_digit_radius_lower_reference": str(radius_reference),
                         "rational_mean_variance_bias_and_final_endpoints_recomputed": True})
    return {"status": "passed", "original_result_sha256": sha(result_path), "review_scope": "three complete original EB numeric receipts",
            "source_c4_manifest_sha256": "c4f3c78db32ec83afe4cd40b2171fa41fad06402aadc663c8d5d44472fb00dce",
            "all_three_registered_certificates": rows, "inner_downward_bias_bound": str(bias[1]),
            "original_full_tree_parity_status_from_result": "retained, not replayed by this zero-neural audit",
            "full_gradient_arrays_or_native_media_recomputed_by_this_script": False,
            "total_law_and_IID_and_original_shape_truthfulness_assumptions_retained": True,
            "new_neural_calls": 0, "new_optimizer_updates": 0}


if __name__ == "__main__":
    import sys
    root, output = map(Path, sys.argv[1:3])
    with output.open("x") as handle:
        json.dump(run(root), handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
