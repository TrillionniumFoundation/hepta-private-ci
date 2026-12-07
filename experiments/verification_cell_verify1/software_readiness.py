"""Evaluate the sealed finite readiness policy without adoption authority.

This is the measured-prediction component of readiness. The native owner still
must verify the exact registered support, signatures, run binding and current
effect permission. A PASS here is not EligibleForIndependentSelection.
"""

import argparse
import json
import math
from pathlib import Path

from .model_protocol import file_sha


def assess(policy, report):
    if policy["schema"] != "hepta.bounded-software-readiness-policy.v1" or policy["purpose"] != "bounded_registered_software_execution":
        raise ValueError("bounded execution policy required")
    if report["schema"] != "hepta.software-finite-qualification.v1" or report["status"] != "FINITE_MEASUREMENTS":
        raise ValueError("actual finite qualification measurements required")
    calibration, observations = report["calibration"], report["observation_status"]
    ece, brier = calibration["ece"], calibration["metrics"]["brier"]
    prior_brier = report["training_prior_baseline"]["confirmation_metrics"]["brier"]
    if any(type(v) not in (float, int) or not math.isfinite(v) or not 0 <= v <= 1 for v in (ece, brier, prior_brier)):
        raise ValueError("finite actual probability measurements required")
    audit = report["original_audit"]
    gates = dict(
        original_source_audit=bool(audit) and all(value is True for value in audit.values()),
        heldout_rows=report["heldout_rows"] >= policy["minimum_heldout_rows"],
        source_groups=report["source_groups"] >= policy["minimum_source_groups"],
        context_coverage=all(report["source_groups_per_context"].get(context, 0) >= policy["minimum_source_groups_per_context"]
                             for context in policy["required_contexts"]),
        complete_actual_observations=(observations["failed_cases"]+observations["not_run_cases"] <= policy["maximum_missing_or_failed_observations"]
            and observations["planned_cases"] == observations["observed_cases"] == observations["attempted_cases"]),
        fixed_calibration_bins=len(calibration["bins"]) == policy["calibration_bins"],
        measured_calibration=ece*1_000_000 <= policy["maximum_measured_ece_ppm"],
        empirical_brier_noninferiority=brier <= prior_brier+policy["maximum_brier_excess_over_training_prior"],
        semantic_ood_honesty=(report["semantic_ood"]["status"] == "NOT_MEASURED"
                             and report["semantic_ood"]["measured_false_acceptance_ppm"] is None),
        no_authority=all(value is False for value in policy["authority"].values()))
    return dict(schema="hepta.software-readiness-measurements.v1", purpose=policy["purpose"],
        status="MEASUREMENTS_PASS" if all(gates.values()) else "HOLD", gates=gates,
        measured=dict(ece=ece, brier=brier, prior_brier=prior_brier, excess_brier=brier-prior_brier),
        eligibility_for_independent_selection=False,
        pending_native_obligations=["original artifact transport and source identity", "exact registered support and real membership probes",
                                    "independent role signatures", "run, generation, selected candidate and expiry binding", "existing effect admission"],
        scope=policy["claim"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("policy")
    parser.add_argument("qualification")
    parser.add_argument("output")
    args = parser.parse_args()
    result = assess(json.loads(Path(args.policy).read_text()), json.loads(Path(args.qualification).read_text()))
    result.update(policy_sha256=file_sha(args.policy), qualification_sha256=file_sha(args.qualification))
    with Path(args.output).open("x") as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2)+"\n")
    print(json.dumps(dict(status=result["status"], gates=result["gates"], measured=result["measured"])))
