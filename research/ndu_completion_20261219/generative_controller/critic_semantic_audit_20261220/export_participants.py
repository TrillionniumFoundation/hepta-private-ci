"""Development-only participant export; never turn revealed data into calibration."""
import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from audit import BASE, HERE, digest, independent_metrics, load, need, originals, write

THEORY = BASE / "continuation_20261220/theory"
sys.path.insert(0, str(THEORY))
from calibrated_selection import Observation, calibrate, select  # noqa: E402


def exp_interval(value, terms=20):
    """Exact rational Taylor enclosure for exp(value), |value| <= 1.

    The positive-series tail after term N has ratio at most a/(N+2).
    For a negative argument, invert both strictly positive bounds.
    """
    need(isinstance(value, F) and abs(value) <= 1 and terms >= 1, "exponential interval domain")
    a, term, partial = abs(value), F(1), F(1)
    for k in range(1, terms + 1):
        term = term * a / k
        partial += term
    tail = term * a / (terms + 1) / (1 - a / (terms + 2))
    lower, upper = partial, partial + tail
    return (1 / upper, 1 / lower) if value < 0 else (lower, upper)


def observation_rows(payload, require_independent=True):
    """Shape/provenance gate; caller must additionally establish independence."""
    need(payload["schema"] == "hepta.ndu.participant-moment-input.v1", "participant schema")
    if require_independent:
        need(payload["data_role"] == "independent_calibration" and payload["independent_calibration_eligible"] is True,
             "revealed development data cannot be used for independent calibration")
    need(payload["unit_kind"] == "participant" and payload["moment_aggregation"] == "mean_of_caption_exponentials", "unit/estimand contract")
    result = {}
    for policy, records in payload["policies"].items():
        need(policy in payload["policy_bindings"], "missing full policy binding")
        result[policy] = tuple(Observation(r["unit"], F(r["failure"]), F(r["moment_lower"]), F(r["moment_upper"])) for r in records)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    identities = {}
    _, frozen = originals(HERE / "original_critic_artifacts.tar.xz", identities)
    audit_manifest = json.loads((HERE / "results/OUTPUT_MANIFEST.json").read_text())
    raw = (HERE / "results/CASE_QUALITY.csv").read_bytes()
    need(digest(raw) == audit_manifest["CASE_QUALITY.csv"]["sha256"], "audited quality identity")
    quality = {(int(r["packet_index"]), r["variant"], r["action"]): r for r in csv.DictReader(raw.decode().splitlines())}
    selection = load(BASE / "generative_controller/new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json", identities)
    target_path = BASE / "conditional_bridge_20261219/reproduction/scoring_only/TARGETS_sealed_test.json"
    target_raw = target_path.read_bytes()
    expected = next(r for r in selection["artifacts"] if r["name"] == "scoring_only/TARGETS_sealed_test.json")
    need((len(target_raw), digest(target_raw)) == (expected["bytes"], expected["sha256"]), "retained target identity")
    targets = {r["packet_index"]: r for r in load(target_path, identities)["packets"]}
    participants = selection["participants"]["sealed_test"]
    profiled = json.loads((HERE / "profiled_results/SUMMARY.json").read_text())
    need(profiled["source_sha256"] == digest((HERE / "profiled_critic.py").read_bytes()), "profiled source binding")
    need(profiled["quality_sha256"] == digest(raw), "profiled label binding")
    policy_data, bindings = {}, {}
    archive_sha = digest((HERE / "original_critic_artifacts.tar.xz").read_bytes())
    for name, policy in frozen["policies"].items():
        policy_data[name] = policy["rows"]
        bindings[name] = {"kind": "original_frozen_policy", "archive_sha256": archive_sha, "policy": name}
    reference_name = "development/profiled_intercept_lambda_1/known_projected"
    policy_data[reference_name] = []
    initial = {r["packet_index"]: r for r in frozen["policies"]["always_initial/known_projected"]["rows"]}
    refined = {r["packet_index"]: r for r in frozen["policies"]["always_refine/known_projected"]["rows"]}
    for i in sorted(targets):
        action = profiled["decisions"]["profiled_intercept"][str(i)]["action"]
        policy_data[reference_name].append((initial if action == "initial" else refined)[i])
    bindings[reference_name] = {"kind": "post_reveal_reference", "heads_sha256": digest((HERE / "profiled_results/PROFILED_HEADS.json").read_bytes()),
                                "source_sha256": profiled["source_sha256"], "frozen_before_this_cohort_labels": False}
    policies, cost_rows, interval_checks = {}, [], 0
    for name, rows in sorted(policy_data.items()):
        need(len(rows) == 32 and {r["packet_index"] for r in rows} == set(targets), "all original test contexts required")
        records = []
        for participant in participants:
            subset = [r for r in rows if targets[r["packet_index"]]["participant_id"] == participant]
            need(len(subset) == 8, "eight original contexts per participant")
            failures, lows, highs, costs = [], [], [], []
            for r in subset:
                i, action = r["packet_index"], r["selected_action"]
                if action == "copy":
                    metric = independent_metrics(r["selected_text"], targets[i]["target_text"], r["damaged_text"])
                    q, exact = metric["missing_character_accuracy"], metric["exact"]
                else:
                    variant = "known_projected" if name == reference_name else frozen["policies"][name]["variant"]
                    item = quality[i, variant, action]
                    q, exact = F(item["missing_character_accuracy"]), item["exact"] == "True"
                tokens = r["trace_cost"]["output_token_count"]
                need(0 <= q <= 1 and 0 <= tokens <= 128, "declared quality and path budget")
                exponent = F(tokens, 256) - q
                lo, hi = exp_interval(exponent)
                with localcontext() as ctx:
                    ctx.prec = 80
                    value = (Decimal(exponent.numerator) / Decimal(exponent.denominator)).exp()
                    need(Decimal(lo.numerator) / lo.denominator <= value <= Decimal(hi.numerator) / hi.denominator, "independent decimal interval check")
                interval_checks += 1
                failures.append(F(not exact)); lows.append(lo); highs.append(hi); costs.append(tokens)
            records.append({"unit": participant, "captions": 8, "failure": str(sum(failures) / 8),
                            "moment_lower": str(sum(lows) / 8), "moment_upper": str(sum(highs) / 8)})
            cost_rows.append({"policy": name, "participant": participant, "caption_count": 8, "replay_output_tokens": sum(costs)})
        policies[name] = records
    need(exp_interval(F(-1))[0] > F(1, 4) and exp_interval(F(1, 2))[1] < F(2), "global rational moment range")
    payload = {"schema": "hepta.ndu.participant-moment-input.v1", "data_role": "development_diagnostic",
        "independent_calibration_eligible": False, "unit_kind": "participant", "moment_aggregation": "mean_of_caption_exponentials",
        "original_split": "already_revealed_sealed_test", "participants": participants, "independent_units_claimed": False,
        "reward": "missing_character_accuracy - output_tokens/256", "failure": "caption is not exactly equal to its reference",
        "rho": "1", "moment_range": ["1/4", "2"], "semantic_false_negative_bound": "0 only for this exact-reference contract",
        "cost_scope": "retained selected-prefix replay; no new generation, online latency or billed dollars",
        "policy_bindings": bindings, "policies": policies, "input_identities": identities,
        "audit_quality_sha256": digest(raw), "source_sha256": digest(Path(__file__).read_bytes())}
    write(args.out / "DEVELOPMENT_PARTICIPANT_INPUTS.json", payload)
    try:
        observation_rows(payload)
    except ValueError as error:
        rejection = str(error)
    else:
        raise AssertionError("development unexpectedly admitted as independent calibration")
    arithmetic = calibrate(observation_rows(payload, require_independent=False), (F(1, 4), F(2)), F(1, 20))
    chosen = select(arithmetic.bounds, F(1, 20))
    write(args.out / "ARITHMETIC_DIAGNOSTIC.json", {"statistical_guarantee_applicable": False, "independent_loader_rejection": rejection,
        "policies": len(policies), "participant_rows_per_policy": len(participants), "interval_checks": interval_checks,
        "radius": str(arithmetic.radius), "tails": arithmetic.tails, "log2_ceiling": arithmetic.log2_ceiling,
        "risk_limit_for_arithmetic_only": "1/20", "selection": None if chosen is None else "unexpected",
        "all_observed_failure_means": sorted({r["failure"] for rows in policies.values() for r in rows}),
        "all_risk_upper_bounds": sorted({str(r.risk_upper) for r in arithmetic.bounds}), "replay_costs": cost_rows,
        "calibrated_selection_source_sha256": digest((THEORY / "calibrated_selection.py").read_bytes())})
    print(json.dumps({"policy_count": len(policies), "units_per_policy": len(participants), "default_independent_admission_rejected": True, "statistical_guarantee_applicable": False}))


if __name__ == "__main__":
    main()
