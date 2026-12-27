"""Post-fit true-model diagnostics and descriptive, paired family intervals."""
from fractions import Fraction
import json
import random
import statistics
import time

from ndu_model import evaluate
from observed_model import truth_coverage, true_point_model
from t6_contract import S, append, digest, file_identity, guard_accepts, save, sync


def coverage_components(spec, box):
    denominator = spec["denominator"]
    rows = []
    for state in range(2):
        for action in range(2):
            rows.append((f"transition.{state}.{action}.next0", box["p0"][state][action],
                         Fraction(spec["transition_next0"][state][action], denominator)))
            rows.append((f"reward.{state}.{action}", box["reward"][state][action],
                         (2 * Fraction(spec["reward_positive"][state][action], denominator) - 1) / 5))
        rows.append((f"terminal.{state}", box["terminal"][state],
                     (2 * Fraction(spec["terminal_positive"][state], denominator) - 1) / 5))
    rows.append(("initial.next0", box["mu0"], Fraction(spec["initial0"], denominator)))
    return [{"component": name, "box_q32": interval,
             "true_rational": [value.numerator, value.denominator],
             "covered": Fraction(interval[0], S) <= value <= Fraction(interval[1], S)}
            for name, interval, value in rows]


def bootstrap_plan(seeds, config):
    strata = [[i for i, seed in enumerate(seeds) if seed % 2 == parity] for parity in (0, 1)]
    if [len(group) for group in strata] != [12, 12]:
        raise AssertionError("Bootstrap strata must retain twelve families each")
    rng = random.Random(config["seed"])
    return [[rng.choice(group) for group in strata for _ in group]
            for _ in range(config["replicates"])]


def paired_summary(gaps, plan):
    samples = sorted(sum(gaps[i] for i in row) / len(row) for row in plan)
    def percentile(q):
        index = q * (len(samples) - 1)
        left = int(index)
        return samples[left] + (samples[min(left + 1, len(samples) - 1)] - samples[left]) * (index - left)
    return {"mean": statistics.mean(gaps), "median": statistics.median(gaps),
            "minimum": min(gaps), "maximum": max(gaps),
            "positive": sum(x > 0 for x in gaps), "negative": sum(x < 0 for x in gaps),
            "zero": sum(x == 0 for x in gaps),
            "paired_stratified_percentile_95": [percentile(.025), percentile(.975)],
            "scope": "descriptive development interval; secondary comparisons unadjusted"}


def assess(output, protocol):
    cpu, wall = time.process_time(), time.perf_counter()
    commit = json.loads((output / "FIT_COMMIT.json").read_text())
    for name, identity in commit["files"].items():
        if file_identity(output / name) != identity:
            raise ValueError("Persisted fit/receipt bytes changed before assessment: " + name)
    fits = json.loads((output / "FIT_RESULTS.json").read_text())
    specs = {row["seed"]: row for row in json.loads((output / "ENVIRONMENT_SPECS.json").read_text())}
    observed = {(row["seed"], row["budget"]): row
                for row in json.loads((output / "OBSERVED_MODELS.json").read_text())}
    truth = {seed: true_point_model(spec) for seed, spec in specs.items()}
    baseline = {seed: evaluate([0.0, 0.0], point, protocol["horizon"])[0] for seed, point in truth.items()}
    coverage = []
    for (seed, budget), data in sorted(observed.items()):
        details = coverage_components(specs[seed], data["confidence_box"])
        checked = truth_coverage(specs[seed], data["confidence_box"])
        if len(details) != 11 or sum(row["covered"] for row in details) != checked["covered"]:
            raise AssertionError("Independent coverage bookkeeping differs")
        coverage.append({"seed": seed, "budget": budget, **checked, "details": details,
                         "confidence_box_sha256": data["confidence_box_sha256"]})
    save(output / "TRUTH_COVERAGE.json", coverage)
    rows = []
    for fit in fits:
        seed = fit["seed"]
        value = evaluate([x / S for x in fit["parameters_q32"]], truth[seed], protocol["horizon"])[0]
        rows.append({"seed": seed, "budget": fit["budget"], "arm": fit["arm"],
                     "gamma": [specs[seed]["gamma_numerator"], specs[seed]["gamma_denominator"]],
                     "parameters_q32": fit["parameters_q32"], "true_model_ndu": value,
                     "zero_policy_ndu": baseline[seed], "gain_over_zero": value - baseline[seed],
                     "accepted": fit["counts"]["accepted"], "rejected": fit["counts"]["rejected"],
                     "accepted_nonzero": fit["counts"]["accepted_nonzero"],
                     "zero_gradients": fit["counts"]["zero_gradients"], "fit_costs": fit["costs"]})
    save(output / "ASSESSMENT_ROWS.json", rows)
    diagnostics = {"guard_proposals": 0, "wrong_accepts_true_gain_nonpositive": 0,
                   "rejected_but_true_gain_positive": 0, "rejected_but_true_gain_above_threshold": 0,
                   "lower_exceeds_binary64_gain_plus_tolerance": 0}
    phase_counts = {"intent": 0, "completed": 0}
    with (output / "PROPOSALS.jsonl").open() as source, (output / "GUARD_DIAGNOSTICS.jsonl").open("xb") as out:
        for line in source:
            proposal = json.loads(line)
            phase_counts[proposal["phase"]] += 1
            if proposal["phase"] != "completed" or proposal["arm"] != "observed_guarded":
                continue
            seed = proposal["seed"]
            before = evaluate([x / S for x in proposal["before_q32"]], truth[seed], protocol["horizon"])[0]
            candidate = evaluate([x / S for x in proposal["candidate_q32"]], truth[seed], protocol["horizon"])[0]
            gain = candidate - before
            bound = proposal["guard"]
            if proposal["accepted"] != guard_accepts(bound):
                raise AssertionError("Recorded acceptance differs from frozen integer gate")
            lower = bound["gain_lower_numerator"] / bound["gain_lower_denominator"]
            wrong = proposal["accepted"] and gain <= 0
            beneficial_rejection = not proposal["accepted"] and gain > 0
            above_threshold_rejection = not proposal["accepted"] and gain > 1e-8
            numerical_violation = lower > gain + protocol["diagnostic_roundoff_tolerance"]
            diagnostics["guard_proposals"] += 1
            diagnostics["wrong_accepts_true_gain_nonpositive"] += wrong
            diagnostics["rejected_but_true_gain_positive"] += beneficial_rejection
            diagnostics["rejected_but_true_gain_above_threshold"] += above_threshold_rejection
            diagnostics["lower_exceeds_binary64_gain_plus_tolerance"] += numerical_violation
            append(out, {"seed": seed, "budget": proposal["budget"], "iteration": proposal["iteration"],
                         "proposal_index": proposal["proposal_index"], "accepted": proposal["accepted"],
                         "before_q32": proposal["before_q32"], "candidate_q32": proposal["candidate_q32"],
                         "true_model_gain_binary64": gain, "guard_lower": lower,
                         "guard_lower_numerator": bound["gain_lower_numerator"],
                         "guard_lower_denominator": bound["gain_lower_denominator"],
                         "box_covers_true_model": truth_coverage(specs[seed], observed[(seed, proposal["budget"])]["confidence_box"])["all_covered"],
                         "wrong_accept": wrong, "rejected_but_true_benefit": beneficial_rejection,
                         "lower_exceeds_binary64_gain_plus_tolerance": numerical_violation})
        sync(out)
    if phase_counts != {"intent": 4608, "completed": 4608} or diagnostics["guard_proposals"] != 1536:
        raise AssertionError("Proposal or diagnostic table incomplete")
    index = {(row["seed"], row["budget"], row["arm"]): row for row in rows}
    plan = bootstrap_plan(protocol["replicate_seeds"], protocol["bootstrap"])
    summaries, comparisons = {}, {}
    for budget in protocol["observation_budgets"]:
        summaries[str(budget)] = {}
        for arm in protocol["arms"]:
            gaps = [index[(seed, budget, arm)]["gain_over_zero"] for seed in protocol["replicate_seeds"]]
            summaries[str(budget)][arm] = paired_summary(gaps, plan)
        gaps = [index[(seed, budget, "observed_guarded")]["true_model_ndu"]
                - index[(seed, budget, "observed_unconstrained")]["true_model_ndu"]
                for seed in protocol["replicate_seeds"]]
        comparisons[str(budget)] = paired_summary(gaps, plan)
    record = {"schema": "hepta.cell.PRED-T6.assessment.v1", "protocol": protocol["id"],
              "fit_rows": len(rows), "coverage_by_budget": {
                  str(b): {"worlds_fully_covered": sum(r["all_covered"] for r in coverage if r["budget"] == b),
                           "components_covered": sum(r["covered"] for r in coverage if r["budget"] == b),
                           "components_total": 24 * 11} for b in protocol["observation_budgets"]},
              "gain_over_zero_by_budget_arm": summaries,
              "guarded_minus_unconstrained_same_budget": comparisons,
              "primary_endpoint": summaries["32768"]["observed_guarded"],
              "guard_diagnostics": diagnostics, "bootstrap_plan_sha256": digest(plan),
              "all_fits_and_native_receipts_persisted_before_truth_diagnostics": True,
              "oracle_explicitly_used_true_model_during_fit": True,
              "assessment_is_same_fixed_true_model_expected_bellman_ndu": True,
              "assessment_is_unseen_world_generalization": False,
              "independent_data_custody": False, "native_forward_or_gradient": False,
              "production_adoption_authority": False, "full_system_net_benefit_claimed": False,
              "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall}
    save(output / "ASSESSMENT_SUMMARY.json", record)
    return record
