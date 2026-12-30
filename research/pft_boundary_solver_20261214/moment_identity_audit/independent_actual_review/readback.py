"""Read actual identity-check output without audit/qualifier imports.

Uses fixed declared moment actions and exact one-entry/one-row deltas.
Does not stream all row products, form a Gram, or solve weights.
"""

from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/scratch/27970ba03330")
SOURCE = ROOT / "hepta-private-ci/research/pft_boundary_solver_20261214/moment_identity_audit"
OUTPUT = Path(__file__).resolve().parent
Q = 1 << 24


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def moment_action(data, challenge):
    # Declared C v, not X^T[X Y] reconstruction.
    return [sum(c * v for c, v in zip(g + b, challenge))
            for g, b in zip(data["gram"], data["rhs"])]


def main():
    result_bytes = (SOURCE / "results.first.json").read_bytes()
    result = json.loads(result_bytes)
    manifest_bytes = (SOURCE / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    challenge_bytes = (SOURCE / "CHALLENGES.json").read_bytes()
    record = json.loads(challenge_bytes)
    data_bytes = gzip.decompress((SOURCE / "fixed_inputs.json.gz").read_bytes())
    fixed = json.loads(data_bytes)
    static_root = ROOT / "theory-audit/moment_identity_static_review_20261214"
    static_readback = json.loads((static_root / "INPUT_READBACK.first.json").read_bytes())
    execution = json.loads((SOURCE / "EXECUTION.first.json").read_bytes())
    checks = {}
    checks["source_manifest_equals_reviewed_bytes"] = manifest["files"] == static_readback["source_at_review"]
    checks["actual_source_bytes_unchanged"] = all(
        identity((SOURCE / name).read_bytes()) == value for name, value in manifest["files"].items())
    checks["independent_static_review_binding"] = manifest["independent_static_review_sha256"] == \
        hashlib.sha256((static_root / "STATIC_REVIEW.zh-CN.md").read_bytes()).hexdigest()
    checks["reported_source_hashes_exact"] = result["source_sha256"] == \
        {name: value["sha256"] for name, value in manifest["files"].items()}
    checks["challenge_file_and_declaration_binding"] = result["challenge_sha256"] == \
        hashlib.sha256(challenge_bytes).hexdigest() == \
        "f126ac1b3701758dffd73842c2567196780d56d8c30de10d182749d03bc13c60" \
        and record["fixed_inputs_sha256"] == hashlib.sha256(data_bytes).hexdigest() \
        == static_readback["prepared_raw"]["sha256"] \
        and record["source_manifest_sha256"] == hashlib.sha256(manifest_bytes).hexdigest()
    checks["recorded_local_stage_order"] = datetime.fromisoformat(manifest["frozen_utc"]) \
        < datetime.fromisoformat(record["generated_utc"]) \
        < datetime.fromisoformat(execution["completed_utc"])
    checks["external_protocol_not_claimed"] = record["external_network_commitment_workflow_executed"] is False \
        and result["probability_claim_requires_external_protocol_conditions"] is True
    challenges = record["challenges"]
    checks["three_48_bit_12_component_vectors"] = len(challenges) == record["independent_rounds"] == 3 \
        and all(len(v) == 12 and all(type(x) is int and -(1 << 47) <= x < 1 << 47 for x in v)
                for v in challenges)
    checks["six_first_cases_and_no_failure"] = result["passed"] is True and result["failure"] is None \
        and [case["name"] for case in result["cases"]] == [case["name"] for case in fixed["cases"]] \
        and len(result["cases"]) == 6
    checks["execution_and_original_logs"] = execution["returncode"] == 0 \
        and execution["stdout_sha256"] == hashlib.sha256((SOURCE / "first.stdout.txt").read_bytes()).hexdigest() \
        and execution["stderr_sha256"] == hashlib.sha256((SOURCE / "first.stderr.txt").read_bytes()).hexdigest() \
        and (SOURCE / "first.stderr.txt").read_bytes() == b""
    stdout = json.loads((SOURCE / "first.stdout.txt").read_bytes())
    checks["stdout_summary_matches_result"] = stdout["passed"] is True \
        and stdout["cases"] == 6 and stdout["failure"] is None and stdout["execution"] == result["execution"]

    # Anchor merged C to the already-returned native from_rows conformance output.
    native_path = ROOT / "runtime-audit/native-peer-conformance-20261214/attempt2/extracted/conformance-results/baseline.stdout.json"
    native_bytes = native_path.read_bytes()
    native = json.loads(native_bytes)
    native_review = json.loads((ROOT / "theory-audit/native_peer_readback_20261214/READBACK.first.json").read_bytes())
    merged = fixed["cases"][2]["data"]
    checks["prior_native_actual_output_identity"] = native_review["passed"] is True \
        and native_review["baseline_output_sha256"] == hashlib.sha256(native_bytes).hexdigest()
    checks["merged_moments_equal_prior_native_from_rows"] = native["sample_count"] == len(merged["rows"]) == 768 \
        and merged["gram"] == [[int(native["gram_q48_decimal"][9 * i + j]) for j in range(9)] for i in range(9)] \
        and merged["rhs"] == [[int(native["rhs_q48_decimal"][9 * a + i]) for a in range(3)] for i in range(9)]

    cases = []
    maximum_reported = 0
    for index, (actual, expected) in enumerate(zip(result["cases"], fixed["cases"])):
        data, outcome = expected["data"], actual["result"]
        n, d, q = len(data["rows"]), data["feature_width"] + 1, data["action_width"]
        case_checks = {
            "data_digest": outcome["data_digest"] == hashlib.sha256(canonical(data)).hexdigest(),
            "challenge_digest": outcome["challenge_digest"] == hashlib.sha256(canonical(challenges)).hexdigest(),
            "expected_case_outcome": actual["expected_accept"] is expected["expected_accept"] \
                and outcome["accepted"] is expected["expected_accept"],
            "exactly_three_rounds": len(outcome["rounds"]) == 3,
            "declared_scope": all(outcome[k] is False for k in [
                "full_gram_reconstructed", "weights_solved",
                "external_source_authority_checked", "external_commitment_timing_checked"]),
        }
        rounds = []
        for challenge, actual_round in zip(challenges, outcome["rounds"]):
            claimed = moment_action(data, challenge)
            if index < 3:
                residual = [0] * d
            elif index == 3:
                residual = [(1 << 48) * challenge[0]] + [0] * (d - 1)
            elif index == 4:
                residual = [challenge[d]] + [0] * (d - 1)
            else:
                # One old row x becomes x+e0. Delta(X^T[X Y]v)
                # equals x*r0 + e0*(x*r+y*s+r0); L-R is its negative.
                old_row = merged["rows"][0]
                x = old_row["features_q24"] + [Q]
                y = old_row["targets_q24"]
                old_inner = sum(a * v for a, v in zip(x + y, challenge))
                residual = [-word * challenge[0] for word in x]
                residual[0] -= old_inner + challenge[0]
            streamed = [left - error for left, error in zip(claimed, residual)]
            actual_claimed = list(map(int, actual_round["claimed"]))
            actual_streamed = list(map(int, actual_round["streamed"]))
            actual_residual = list(map(int, actual_round["residual"]))
            products = n * (2 * d + q) + d * (d + q)
            reported_max = int(actual_round["maximum_absolute_intermediate"])
            maximum_reported = max(maximum_reported, reported_max)
            domain_sum_bound = n * (d + q) * (1 << 54) * (1 << 47)
            exposed = max(map(abs, actual_claimed + actual_streamed + actual_residual))
            round_checks = {
                "declared_action_exact": actual_claimed == claimed,
                "structured_delta_residual_exact": actual_residual == residual,
                "actual_streamed_vector_consistent": actual_streamed == streamed,
                "accepted_matches_exact_residual": actual_round["accepted"] is (not any(residual)),
                "multiplication_count": actual_round["multiplications"] == products,
                "addition_count": actual_round["additions"] == products + d,
                "reported_max_encloses_exposed_and_in_domain": exposed <= reported_max <= 2 * domain_sum_bound < (1 << 127),
            }
            rounds.append({"checks": round_checks, "expected_residual": list(map(str, residual)),
                           "reported_maximum_absolute_intermediate": str(reported_max),
                           "domain_difference_bound": str(2 * domain_sum_bound)})
        case_checks["all_round_readbacks"] = all(all(r["checks"].values()) for r in rounds)
        cases.append({"name": actual["name"], "checks": case_checks, "rounds": rounds})
    checks["all_six_case_and_eighteen_round_readbacks"] = all(all(case["checks"].values()) for case in cases)
    expected_alphabet = [
        {"name": "one_coordinate", "accepted": 9, "total": 27, "bound_count": 9},
        {"name": "three_coordinates", "accepted": 7, "total": 27, "bound_count": 9},
    ]
    # 9: one zero coordinate, two free. 7: all zero or six permutations of (-1,0,1).
    checks["tiny_alphabet_counts_by_combinatorics"] = result["small_alphabet"] == expected_alphabet
    adaptive = result["known_challenge_counterexample"]
    error = adaptive["nonzero_rhs_error"]
    checks["public_challenge_counterexample_scope"] = adaptive["accepted"] is True \
        and adaptive["conditions_satisfied"] is False and error == [15, 30, 15, -30] \
        and all(sum(a * b for a, b in zip(error, v[2:])) == 0 for v in adaptive["challenges"])
    names = ["row_float", "row_bool", "row_out_of_range", "moment_out_of_range", "moment_shape",
             "duplicate_row_id", "zero_width", "challenge_out_of_range", "challenge_empty", "challenge_shape"]
    reasons = ["row word", "row word", "row word", "moment word", "moment shape",
               "sample identity", "feature width", "challenge word", "challenge count", "challenge shape"]
    checks["all_ten_rejections_retained"] = result["rejections"] == [
        {"name": name, "rejected": True, "reason": reason} for name, reason in zip(names, reasons)]
    max_inner = 81 * (1 << 74)
    max_outer = 81 * (1 << 101)
    max_accumulator = 81 * (1 << 117)
    bounds = result["domain_bounds"]
    checks["i128_analytic_extremes_exact"] = [int(bounds[k]) for k in [
        "max_inner_dot", "max_outer_product", "max_accumulator", "max_difference"]] \
        == [max_inner, max_outer, max_accumulator, 2 * max_accumulator] \
        and max_inner < 1 << 81 and max_outer < 1 << 108 and max_accumulator < 1 << 124 \
        and 2 * max_accumulator < 1 << 125 and bounds["less_than_i128_max"] is True
    checks["operation_counts_exact"] = {k: result["operation_counts"][k] for k in [
        "maximum_profile_three_challenges", "maximum_profile_symmetric_full",
        "actual_merged_three_challenges", "actual_merged_symmetric_full"]} == {
            "maximum_profile_three_challenges": 28720563, "maximum_profile_symmetric_full": 208732160,
            "actual_merged_three_challenges": 48708, "actual_merged_symmetric_full": 55296}
    checks["theoretical_probability_not_empirical"] = \
        result["theoretical_wrong_fixed_claim_acceptance_upper_bound"] == "1/2^144" \
        and result["probability_claim_requires_external_protocol_conditions"] is True
    output = {"schema": "hepta.owner-row-moment-identity.independent-actual-readback.v1",
              "passed": all(checks.values()), "checks": checks, "top_level_check_count": len(checks),
              "case_readbacks": cases, "result_identity": identity(result_bytes),
              "challenge_identity": identity(challenge_bytes), "source_manifest_identity": identity(manifest_bytes),
              "prior_native_baseline_identity": identity(native_bytes),
              "maximum_reported_intermediate": str(maximum_reported),
              "execution_observed": result["execution"], "subprocess_execution_observed": execution,
              "audit_or_qualifier_called": False, "full_gram_reconstructed": False,
              "all_rows_restreamed": False, "weights_solved": False,
              "scope": "Declared moment actions, actual returned vectors, structured one-entry/one-row deltas, counts, frozen identities and analytic range checks. The exact largest hidden intermediate was not recomputed; its reported value encloses exposed outputs and is within the proved input-domain bound. Random-source quality and external network commitment are not established by this readback."}
    with (OUTPUT / "READBACK.first.json").open("x") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"passed": output["passed"], "check_count": len(checks),
                      "failed": [key for key, value in checks.items() if not value],
                      "result_identity": output["result_identity"],
                      "maximum_reported_intermediate": output["maximum_reported_intermediate"]}))
    if not output["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
