"""Freeze fifteen raw-output prefix policies using initial observations only."""
import argparse
from fractions import Fraction as F
from pathlib import Path

from freeze_decisions import ledger, need, read, sha, write
from .contracts import FIT_SOURCES, load_frozen_critics, read_plan, source_identities
from .data import SPLITS, load_cohort
from .inference import decide

DIAGNOSTICS = ("score_reduction_wall_seconds", "whole_output_validation_wall_seconds", "output_persistence_wall_seconds")
SOURCES = FIT_SOURCES + ("constrained_controller/predict.py",)


def prefix_row(packet, indexed, action, decision=None):
    index = packet["packet_index"]
    prefix = [] if action == "copy" else [indexed[index, "initial"]] + ([indexed[index, "refine"]] if action == "refine" else [])
    text = packet["damaged_text"] if action == "copy" else indexed[index, action]["raw_text"]
    result = {"packet_index": index, "damaged_text": packet["damaged_text"], "selected_action": action,
        "selected_text": text, "selected_text_sha256": sha(text.encode("ascii")),
        "prefix_actions": [row["action"] for row in prefix], "trace_cost": ledger(prefix),
        "trace_diagnostics": {field: sum(row[field] for row in prefix) for field in DIAGNOSTICS},
        "original_record_sha256": [row["decoded_record_sha256"] for row in prefix]}
    if decision is not None:
        result["decision"] = decision
    return result


def make_decisions(suite, packets, indexed, plan):
    policies = {}
    for family, selection in suite["selected"].items():
        candidate = suite["candidates"][selection["candidate"]]
        rows = []
        for index in sorted(SPLITS["sealed_test"]):
            initial = indexed[index, "initial"]
            decision = decide(initial["features"][candidate["feature_family"]], initial["output_token_count"],
                candidate["heads"], candidate["feature_family"], candidate["method"], float(F(candidate["eta"])), plan["token_budget"])
            rows.append(prefix_row(packets[index], indexed, decision["action"], decision))
        policies[family] = {"kind": candidate["method"], "feature_family": candidate["feature_family"],
            "eta": candidate["eta"], "variant": "raw", "candidate": selection["candidate"], "rows": rows}
    for name, action in (("always_initial/raw", "initial"), ("always_refine/raw", "refine"), ("input_copy", "copy")):
        policies[name] = {"kind": "fixed_baseline", "feature_family": None, "eta": None, "variant": "raw",
            "rows": [prefix_row(packets[index], indexed, action) for index in sorted(SPLITS["sealed_test"])]}
    need(len(policies) == plan["offline_policies"]["policy_count"] == 15, "all declared raw prefix policies")
    return {"schema": "hepta.ndu.frozen-raw-constrained-prefixes.v1", "policies": policies,
        "sealed_targets_read": False, "test_target_scores_computed": False,
        "counterfactual_prefix_replay": True, "online_policy_latency_measured": False,
        "selected_regularization_uses_test_targets": False, "raw_outputs_postprocessed": False,
        "observed_branches_only": True, "inference_uses_initial_observations_only": True,
        "trace_diagnostic_costs_are_additional_to_call_wall": False,
        "trace_diagnostic_scope": "score reduction and whole-output validation are nested in call wall; persistence follows it"}


def save_decisions(result, identities, admission, out):
    result["input_artifacts"] = {**admission["input_artifacts"], **identities}
    result["actual_batch"] = admission["actual_batch"]
    result["source_sha256"] = source_identities(SOURCES)
    write(out / "TEST_DECISIONS.json", result)
    write(out / "TEST_DECISIONS_FIXED_BEFORE_SCORING.json", {
        "decisions_sha256": sha((out / "TEST_DECISIONS.json").read_bytes()),
        "critics_sha256": identities["critics"]["sha256"], "sealed_targets_read": False,
        "policy_count": len(result["policies"]), "test_packet_count": 32})


def validate_decisions(path, marker_path, suite, critic_ids, packets, indexed, admission, plan):
    decisions, identity = read(path)
    fixed, fixed_id = read(marker_path)
    need(fixed["decisions_sha256"] == identity["sha256"] and fixed["critics_sha256"] == critic_ids["critics"]["sha256"], "frozen raw decision identities")
    need(fixed["sealed_targets_read"] is False and fixed["policy_count"] == 15 and fixed["test_packet_count"] == 32, "complete unscored decision marker")
    need(decisions["source_sha256"] == source_identities(SOURCES), "decision source identities")
    expected = make_decisions(suite, packets, indexed, plan)
    need(all(decisions[key] == value for key, value in expected.items()), "independently replayed every frozen policy decision and raw prefix")
    need(decisions["actual_batch"] == admission["actual_batch"], "full physical batch versus replay cost")
    for name, reference in {**admission["input_artifacts"], **critic_ids}.items():
        need(all(decisions["input_artifacts"][name][key] == reference[key] for key in ("bytes", "sha256")), "decision input identity " + name)
    return decisions, {"decisions": identity, "decisions_fixed": fixed_id}


def main():
    parser = argparse.ArgumentParser()
    for name in ("artifacts", "bundle", "selection-manifest", "critics", "critics-fixed", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    identities = {}
    try:
        plan, _ = read_plan()
        packets, indexed, _, admission = load_cohort(args.artifacts, args.bundle, args.selection_manifest)
        suite, identities, _ = load_frozen_critics(args.critics, args.critics_fixed, admission, plan)
        save_decisions(make_decisions(suite, packets, indexed, plan), identities, admission, args.out)
    except Exception as error:
        write(args.out / "DECISION_FAILURE.json", {"type": type(error).__name__, "error": str(error),
            "input_artifacts": identities, "sealed_targets_read": False, "scientific_test_result_produced": False})
        raise


if __name__ == "__main__":
    main()
