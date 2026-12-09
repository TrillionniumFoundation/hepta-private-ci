"""Outward native full-Q payoffs, monotone RR intervals, and one-look bounds."""

from fractions import Fraction as F
import gzip
import json

from admission import require, sha, write
from numeric.certified_intervals import log_scalar
from numeric.subtree_eb import sqrt_up


def enclose(lo, hi, lower, upper, bits=64):
    scale = 1 << bits
    a = F((lo * scale).numerator // (lo * scale).denominator, scale)
    b = F(-((-hi * scale).numerator // (-hi * scale).denominator), scale)
    return max(a, lower), min(b, upper)


def attach_values(leaves, targets, weights, bits=64):
    from proper_joint_data_v1.kernel_intervals import pair_record
    require(leaves and len(targets) == len(weights) and all(w > 0 for w in weights)
            and sum(weights, F()) == 1, "Missing actual outputs or full target law")
    pairs = 0
    for leaf in leaves:
        lo, hi, records = F(), F(), []
        for index, (target, weight) in enumerate(zip(targets, weights, strict=True)):
            record = pair_record(leaf["observation"], target)
            a, b = (F(int(record[key][0]), int(record[key][1])) for key in ("lower", "upper"))
            lo += weight / (1 + b)
            hi += weight / (1 + a)
            records.append({"target_index": index, "weight": str(weight), "joint_kernel": record})
            pairs += 1
        interval = enclose(lo, hi, F(1, 2), F(1), bits)
        require(F(1, 2) <= interval[0] <= lo <= hi <= interval[1] <= 1, "Native terminal interval failed")
        leaf["node"]["inverse_interval"] = list(map(str, interval))
        destination = leaf["directory"]
        with gzip.open(destination / "TARGET_KERNELS.json.gz", "xt") as handle:
            json.dump(records, handle, sort_keys=True, allow_nan=False)
        write(destination / "VALUE.json", {"definition": "sum_Q weight/(1+joint_native_kernel)",
              "inverse_interval": list(map(str, interval)), "target_pairs": len(records),
              "dyadic_bits": bits, "kernel_records_sha256": sha(destination / "TARGET_KERNELS.json.gz")})
    return {"actual_complete_target_kernel_pairs": pairs, "leaf_count": len(leaves),
            "exact_full_conditional_target_integration": True, "leaf_interval_bits": bits}


def root_interval(tree, shape, p, bits=64):
    upper, _, _, lower, _ = p.constants()

    def visit(node, geometry):
        depth = geometry["depth"]
        require(node["depth"] == depth and node["address"] == geometry["address"], "Value/shape binding changed")
        if depth == p.horizon:
            lo, hi = map(F, node["inverse_interval"])
        else:
            require(len(node["children"]) == len(geometry["children"]), "Value reader lost a registered child")
            children = [visit(a, b) for a, b in zip(node["children"], geometry["children"], strict=True)]
            endpoints = []
            for index in (0, 1):
                complement = F(1)
                for child in children:
                    complement *= 1 - child[index] / upper[depth + 1]
                endpoints.append(upper[depth] * (1 - complement))
            lo, hi = enclose(*endpoints, lower[depth], upper[depth], bits)
        require(lower[depth] <= lo <= hi <= upper[depth], "Outward RR recursion left its sample envelope")
        node["rr_inverse_interval"] = [str(lo), str(hi)]
        return lo, hi

    return visit(tree, shape)


def certificate(intervals, p, alpha=F(1, 60), expected_n=64):
    require(len(intervals) == expected_n and expected_n == 64 and alpha == F(1, 60),
            "The preregistered single-look family changed")
    upper, _, _, lower, true_lower = p.constants()
    a, b = lower[0], upper[0]
    require(all(a <= lo <= hi <= b for lo, hi in intervals), "Invalid whole-root observations")
    n = len(intervals)
    mean_lo, mean_hi = [sum(pair[k] for pair in intervals) / n for k in (0, 1)]
    log_upper = log_scalar(2 / alpha).hi
    radius = sqrt_up((b - a) ** 2 * log_upper / (2 * n))
    j_lo, j_hi = max(a, mean_lo - radius), min(b, mean_hi + radius)
    bias = F(p.bounds()["root_bias_bound"])
    w_lo, w_hi = max(true_lower[0], j_lo), min(b, j_hi + bias)
    require(w_lo <= w_hi, "Registered confidence set is empty; do not repair or replace it")
    return {"method": "Two-sided fixed-look Hoeffding for complete RR roots plus one-sided cap bias",
            "independent_whole_roots": n, "alpha_per_input": str(alpha), "family_alpha_three_inputs": "1/20",
            "sample_bounds": list(map(str, (a, b))), "sample_mean_outward": list(map(str, (mean_lo, mean_hi))),
            "radius_upper": str(radius), "capped_expectation_interval": list(map(str, (j_lo, j_hi))),
            "cap_bias_bound": str(bias), "population_inverse_interval": list(map(str, (w_lo, w_hi))),
            "population_utility_interval": list(map(str, (1 / w_hi, 1 / w_lo))),
            "previous_or_control_roots_included": False, "source_gradient_target_remains_J_L": True,
            "conditional_total_law_IID_and_truthful_adapter_assumptions": True}
