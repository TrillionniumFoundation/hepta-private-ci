"""Freeze all sealed-input decisions and outputs; this command cannot load labels."""
import argparse
from fractions import Fraction as F
from pathlib import Path

from critic import CRITIC_PLAN_SHA256, decide, features
from critic_data import SPLITS, admit
from freeze_decisions import HERE, ledger, need, read, select_action, sha, write


def make_decisions(suite, packets, indexed):
    policies = {}
    for family, selection in suite["selected"].items():
        candidate = suite["candidates"][selection["candidate"]]
        rows = []
        for index in sorted(SPLITS["sealed_test"]):
            packet, initial = packets[index], indexed[index, "initial"]
            decision = decide(features(packet["damaged_text"], initial), initial["output_token_count"],
                              candidate["heads"], candidate["method"], float(F(candidate["eta"])))
            chosen = indexed[index, decision["action"]]
            prefix = [initial]+([chosen] if decision["action"] == "refine" else [])
            text = chosen[candidate["variant"]]
            rows.append({"packet_index": index, "damaged_text": packet["damaged_text"],
                         "selected_action": decision["action"], "selected_text": text,
                         "selected_text_sha256": sha(text.encode()), "decision": decision,
                         "prefix_actions": [row["action"] for row in prefix], "trace_cost": ledger(prefix)})
        policies[family] = {"kind": candidate["method"], "eta": candidate["eta"], "variant": candidate["variant"],
                            "candidate": selection["candidate"], "rows": rows}
    for policy in ("initial", "refine", "constraint_gate", "constraint_or_unknown_gate", "constraint_or_unknown_token96", "copy"):
        for variant in (("cleaned",) if policy == "copy" else ("cleaned", "known_projected")):
            rows = []
            for index in sorted(SPLITS["sealed_test"]):
                packet, initial = packets[index], indexed[index, "initial"]
                action = "copy" if policy == "copy" else select_action(policy, initial, packet["damaged_text"])
                text = packet["damaged_text"] if action == "copy" else indexed[index, action][variant]
                prefix = [] if action == "copy" else [initial]+([indexed[index, "refine"]] if action == "refine" else [])
                rows.append({"packet_index": index, "damaged_text": packet["damaged_text"], "selected_action": action,
                             "selected_text": text, "selected_text_sha256": sha(text.encode()),
                             "prefix_actions": [row["action"] for row in prefix], "trace_cost": ledger(prefix)})
            name = "input_copy" if policy == "copy" else ("always_"+policy if policy in ("initial", "refine") else "rule/"+policy)+"/"+variant
            policies[name] = {"kind": "fixed_baseline", "eta": None, "variant": variant, "rows": rows}
    return {"schema": "hepta.ndu.frozen-sealed-critic-prefixes.v1", "policies": policies,
            "sealed_targets_read": False, "test_target_scores_computed": False,
            "counterfactual_prefix_replay": True, "online_policy_latency_measured": False,
            "selected_regularization_uses_test_targets": False}


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "outputs", "runtime", "fixed", "critics", "critics-fixed", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    identities = {}
    try:
        suite, identities["critics"] = read(args.critics)
        marker, identities["critics_fixed"] = read(args.critics_fixed)
        need(marker["critic_sha256"] == identities["critics"]["sha256"] and marker["sealed_targets_read"] is False, "unfrozen critic")
        need(marker["critic_plan_sha256"] == CRITIC_PLAN_SHA256, "critic plan identity")
        need(suite["source_sha256"]["critic.py"] == sha((HERE/"critic.py").read_bytes()), "critic arithmetic changed after fitting")
        need(suite["source_sha256"]["critic_inference.py"] == sha((HERE/"critic_inference.py").read_bytes()), "portable inference changed after fitting")
        values = {}
        for name in ("inputs", "outputs", "runtime", "fixed"):
            values[name], identities[name] = read(getattr(args, name))
        packets, indexed = admit(**values, output_sha=identities["outputs"]["sha256"])
        result = make_decisions(suite, packets, indexed)
        result["input_artifacts"] = identities
        result["actual_batch"] = {"all_recorded_call_cost": ledger(values["outputs"]["records"]),
                                  "run_wall_seconds": values["runtime"]["wall_seconds"], "uncertain_physical_call_count": 0}
        result["source_sha256"] = sha(Path(__file__).read_bytes())
        write(args.out/"TEST_DECISIONS.json", result)
        write(args.out/"TEST_DECISIONS_FIXED_BEFORE_SCORING.json", {"decisions_sha256": sha((args.out/"TEST_DECISIONS.json").read_bytes()),
              "critics_sha256": identities["critics"]["sha256"], "sealed_targets_read": False,
              "policy_count": len(result["policies"]), "test_packet_count": 32})
    except Exception as error:
        write(args.out/"DECISION_FAILURE.json", {"type": type(error).__name__, "error": str(error), "input_artifacts": identities,
              "sealed_targets_read": False, "scientific_test_result_produced": False})
        raise


if __name__ == "__main__":
    main()
