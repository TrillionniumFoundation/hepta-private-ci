"""Full-vocabulary measured KL, with the original exact native retention gate."""
import math
import numpy as np
from kl_metrics import measured_retention, native_row
import retention64_inputs as I

V = 50304


def measured_full_kl(before, after, work):
    native_row(before)
    native_row(after)
    work["pairs_attempted"] += 1
    values = []
    underflow = []
    for array in (before, after):
        x = array.astype(np.float64)
        shift = float(np.max(x))
        centered = x - shift
        work["exp_batches_attempted"] += 1
        work["exp_arguments_submitted"] += V
        mass = np.exp(centered)
        work["exp_batches_returned"] += 1
        work["exp_arguments_returned"] += V
        I.require(np.isfinite(mass).all() and np.all(mass >= 0), "FINITE_EXP_MASSES")
        zeros = int(np.count_nonzero(mass == 0))
        underflow.append(zeros)
        work["underflowed_exp_arguments"] += zeros
        work["normalization_sums_attempted"] += 1
        total = float(np.sum(mass, dtype=np.float64))
        work["normalization_sums_returned"] += 1
        I.require(math.isfinite(total) and total >= 1, "POSITIVE_FINITE_NORMALIZATION")
        work["scalar_logs_attempted"] += 1
        logtotal = math.log(total)
        work["scalar_logs_returned"] += 1
        logprob = centered - logtotal
        I.require(np.isfinite(logprob).all(), "FINITE_LOG_PROBABILITY")
        values.append((mass/total, logprob))
        work["exp_batches_validated"] += 1
        work["normalization_sums_validated"] += 1
        work["scalar_logs_validated"] += 1
    work["KL_sum_batches_attempted"] += 1
    value = float(np.sum(values[0][0]*(values[0][1]-values[1][1]), dtype=np.float64))
    work["KL_sum_batches_returned"] += 1
    I.require(math.isfinite(value), "FINITE_APPROXIMATE_KL")
    work["KL_sum_batches_validated"] += 1
    work["pairs_validated"] += 1
    return {"parent_to_candidate_KL_F64": value, "parent_to_candidate_KL_F64_hex": value.hex(),
            "direction": "parent||candidate", "temperature": 1,
            "vocabulary": V, "used_complete_vocabulary": True,
            "exp_underflow_count_parent": underflow[0],
            "exp_underflow_count_candidate": underflow[1],
            "negative_roundoff_not_clamped": True, "is_acceptance_gate": False,
            "strict_real_softmax_interval": None,
            "scope": "stabilized NumPy binary64 exp/sum and math.log; measurement only"}


def measure_pair(before, after, work):
    work["exact_native_pairs_attempted"] += 1
    exact = measured_retention(before, after)
    work["exact_native_pairs_returned"] += 1
    I.require(type(exact["passed"]) is bool and type(exact["argmax_unchanged"]) is bool,
              "NATIVE_RETENTION_RECORD")
    work["exact_native_pairs_validated"] += 1
    approximate = measured_full_kl(before, after, work)
    return {**exact, "full_vocabulary_KL": approximate}


def aggregate(rows):
    I.require(len(rows) == 64, "COMPLETE_64_METRICS")
    vals = [r["full_vocabulary_KL"]["parent_to_candidate_KL_F64"] for r in rows]
    ordered = sorted(vals)
    return {"prefixes": 64,
            "strict_1_over_5000_passes": sum(r["max_difference_at_most_1_over_5000"] for r in rows),
            "argmax_unchanged_count": sum(r["argmax_unchanged"] for r in rows),
            "joint_retention_passes": sum(r["passed"] for r in rows),
            "all_strict_protections": all(r["max_difference_at_most_1_over_5000"] for r in rows),
            "all_argmax_unchanged": all(r["argmax_unchanged"] for r in rows),
            "all_retention": all(r["passed"] for r in rows),
            "approximate_full_KL": {"minimum": min(vals), "maximum": max(vals),
                "mean": math.fsum(vals)/64, "median": (ordered[31]+ordered[32])/2,
                "negative_roundoff_values": sum(x < 0 for x in vals),
                "rigorous_interval": None, "is_acceptance_gate": False}}
