"""Check the fixed logarithmic factors for two adaptive prospective studies.

This arithmetic check does not establish the sampling or concentration theorem's
assumptions. It shows that the unchanged first-study factor 14 already covers
alpha=1/40, and that the second study's frozen factor 15 covers alpha=1/40.
"""
import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path


def check():
    studies = []
    for name, family_size, log_factor, pairs in (
        ("three_arm_shared_head", 9090, 14, 128),
        ("five_arm_hia_clock_scope", 15150, 15, 512),
    ):
        alpha = Fraction(1, 40)
        term = partial = Fraction(1)
        for k in range(1, 25):
            term *= Fraction(log_factor, k)
            partial += term
        threshold = 2 * family_size / alpha
        if not partial > threshold:
            raise ValueError("EXPONENTIAL_LOWER_SUM_DOES_NOT_COVER_FAMILY")
        studies.append({
            "study": name,
            "independent_paired_units": pairs,
            "family_size": family_size,
            "familywise_failure_allowance": str(alpha),
            "frozen_log_factor": log_factor,
            "positive_exponential_partial_sum_terms": 25,
            "exact_partial_sum": str(partial),
            "exact_required_threshold": str(threshold),
            "strict_inequality_verified": True,
        })
    return {
        "schema": "hepta.wsp.two-prospective-studies.error-budget.v1",
        "passed": True,
        "studies": studies,
        "combined_failure_upper_bound": "1/20",
        "first_original_report_alpha_unchanged": "1/20",
        "first_bounds_numerically_changed": False,
        "second_hypothesis_may_depend_on_first_study": True,
        "assumptions": [
            "Each study has valid simultaneous bounds at its stated log factor.",
            "The first study's candidate set and all reported coordinates were frozen before its fresh sample.",
            "The second study's five arms, comparison family and protocol are frozen before its separate fresh sample.",
            "Conditional on the full prior history, the second study obeys its stated independent-pair sampling law.",
            "No extra adaptive runs, replacements, or omitted study outcomes are covered by this two-study statement.",
        ],
        "new_worlds_generated": 0,
        "new_model_forwards": 0,
        "world_sampling_independently_audited_by_this_script": False,
        "scope": "Only these two prospective study families, not the complete historical research program.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = check()
    result["checker_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result))
