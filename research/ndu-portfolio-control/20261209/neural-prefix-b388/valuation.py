"""Exact full-Q reciprocal payoff intervals on actual decoded joint media."""

from fractions import Fraction as F
import gzip
import json

from proper_joint_data_v1.kernel_intervals import pair_record
from native_tree import require, sha, write


def fraction(pair):
    return F(int(pair[0]), int(pair[1]))


def attach_values(leaves, targets, weights, bits=64):
    require(len(leaves) == 128 and len(targets) == len(weights)
            and all(w > 0 for w in weights) and sum(weights, F()) == 1, "Complete target law required")
    scale = 1 << bits
    pair_count = 0
    for leaf in leaves:
        lower, upper, records = F(), F(), []
        for index, (target, weight) in enumerate(zip(targets, weights, strict=True)):
            record = pair_record(leaf["observation"], target)
            lo, hi = fraction(record["lower"]), fraction(record["upper"])
            lower += weight / (1 + hi)
            upper += weight / (1 + lo)
            records.append({"target_index": index, "weight": str(weight), "joint_kernel": record})
            pair_count += 1
        low_int = lower.numerator * scale // lower.denominator
        high_int = -((-upper.numerator * scale) // upper.denominator)
        enclosure = F(low_int, scale), F(high_int, scale)
        require(F(1, 2) <= enclosure[0] <= lower <= upper <= enclosure[1] <= 1,
                "Directed terminal reciprocal-payoff enclosure failed")
        leaf["node"]["inverse_interval"] = list(map(str, enclosure))
        destination = leaf["directory"]
        with gzip.open(destination / "TARGET_KERNELS.json.gz", "xt") as handle:
            json.dump(records, handle, sort_keys=True, allow_nan=False)
        write(destination / "VALUE.json", {"definition": "sum_Q weight/(1+joint_native_kernel)",
              "inverse_interval": list(map(str, enclosure)), "target_pairs": len(records),
              "dyadic_bits": bits, "per_endpoint_rounding_error_bound": str(F(1, scale)),
              "kernel_records_sha256": sha(destination / "TARGET_KERNELS.json.gz"),
              "target_mass": "1", "terminal_payoff_range": ["1", "2"]})
    return {"actual_complete_target_kernel_pairs": pair_count, "leaf_count": len(leaves),
            "exact_full_conditional_target_integration": True, "leaf_interval_bits": bits,
            "all_leaf_media_preceded_case_target_evaluation": True}
