"""Train on train labels, select regularization on calibration, freeze all heads."""
import argparse
from decimal import Decimal
from fractions import Fraction as F
import json
from pathlib import Path

import numpy as np

from critic import CRITIC_PLAN_SHA256, decide, fit_expected_value, fit_log_moment
from critic_inference import ARITHMETIC, FEATURES
from critic_data import admit, labeled_examples
from freeze_decisions import HERE, need, read, sha, write
from score_decisions import ce


def fit_suite(training, calibration, plan):
    need(training and calibration and all(r["experimental_split"] == "train" for r in training)
         and all(r["experimental_split"] == "calibration" for r in calibration), "fit/selection split")
    need({r["participant_id"] for r in training}.isdisjoint({r["participant_id"] for r in calibration}), "participant overlap")
    need({r["packet_index"] for r in training}.isdisjoint({r["packet_index"] for r in calibration}), "packet overlap")
    x = np.asarray([r["features"] for r in training], dtype=np.float64)
    need(x.shape[1] == 7, "frozen feature count")
    candidates, selected = {}, {}
    for variant in plan["terminal_variants"]:
        for rate_text in plan["output_token_utility_rates"]:
            eta = F(rate_text)
            for method in ("ndu", "expected_value"):
                family = method+"/"+variant+"/eta_"+rate_text.replace("/", "_")
                family_candidates = []
                for lambda_text in plan["regularization_candidates"]:
                    regularization = float(F(lambda_text))
                    targets = {}
                    for action in ("stop", "refine"):
                        quality = np.array([float(F(r["quality"][variant][action])) for r in training])
                        need(np.isfinite(quality).all() and ((0 <= quality) & (quality <= 1)).all(), "quality range")
                        cost = np.array([r["refine_output_tokens"] if action == "refine" else 0 for r in training])*float(eta)
                        targets[action] = np.exp(cost-quality) if method == "ndu" else quality-cost
                    fitter = fit_log_moment if method == "ndu" else fit_expected_value
                    heads = {action: fitter(x, target, regularization) for action, target in targets.items()}
                    decisions = [decide(r["features"], r["initial_output_tokens"], heads, method, float(eta), plan["token_budget"]) for r in calibration]
                    quality = [F(r["quality"][variant]["refine" if d["action"] == "refine" else "stop"]) for r, d in zip(calibration, decisions)]
                    tokens = [r["initial_output_tokens"]+(r["refine_output_tokens"] if d["action"] == "refine" else 0) for r, d in zip(calibration, decisions)]
                    value = ce(quality, tokens, eta)
                    key = family+"/lambda_"+lambda_text.replace("/", "_")
                    candidates[key] = {"method": method, "variant": variant, "eta": rate_text,
                                       "regularization": lambda_text, "heads": heads, "calibration_net_ce": value,
                                       "calibration_decisions": [{"packet_index": r["packet_index"], **d} for r, d in zip(calibration, decisions)],
                                       "calibration_cost_includes_initial_tokens": True}
                    family_candidates.append(key)
                best_value = max(Decimal(candidates[k]["calibration_net_ce"]) for k in family_candidates)
                tied = [k for k in family_candidates if best_value-Decimal(candidates[k]["calibration_net_ce"]) <= Decimal("1e-12")]
                chosen = max(tied, key=lambda k: F(candidates[k]["regularization"]))
                selected[family] = {"candidate": chosen, "regularization": candidates[chosen]["regularization"],
                                    "calibration_net_ce": candidates[chosen]["calibration_net_ce"],
                                    "within_tolerance_candidates": tied}
    return {"schema": "hepta.ndu.fitted-conditional-moment-critic-suite.v1", "candidates": candidates, "selected": selected,
            "train_packet_indices": [r["packet_index"] for r in training],
            "calibration_packet_indices": [r["packet_index"] for r in calibration],
            "train_participants": sorted({r["participant_id"] for r in training}),
            "calibration_participants": sorted({r["participant_id"] for r in calibration}),
            "sealed_targets_read": False, "decoder_training_calls": 0, "ridge_loss_normalization": "mean square divided by two",
            "regularization_choice_uses_initial_token_cost": True, "all_candidates_retained": True,
            "numerical_diagnostics_are_strict_real_bounds": False}


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "outputs", "runtime", "fixed", "selection-manifest", "train-targets", "calibration-targets", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    values, identities = {}, {}
    try:
        for name in ("inputs", "outputs", "runtime", "fixed"):
            values[name], identities[name] = read(getattr(args, name))
        packets, indexed = admit(**values, output_sha=identities["outputs"]["sha256"])
        plan, identities["critic_plan"] = read(HERE/"CRITIC_PLAN.json")
        need(identities["critic_plan"]["sha256"] == CRITIC_PLAN_SHA256, "frozen critic plan changed")
        need(plan["features"] == list(FEATURES), "inference feature order")
        # No test-target path exists in this CLI. Both requested filenames and label scopes are checked.
        need(args.train_targets.name == "TARGETS_train.json" and args.calibration_targets.name == "TARGETS_calibration.json", "training label file roles")
        selection, identities["selection_manifest"] = read(args.selection_manifest)
        training_targets, identities["train_targets"] = read(args.train_targets)
        calibration_targets, identities["calibration_targets"] = read(args.calibration_targets)
        for split, key in (("train", "train_targets"), ("calibration", "calibration_targets")):
            expected = next(item for item in selection["artifacts"] if item["name"] == "scoring_only/TARGETS_"+split+".json")
            need(expected["sha256"] == identities[key]["sha256"] and expected["bytes"] == identities[key]["bytes"], "selected label identity")
        training = labeled_examples(packets, indexed, training_targets, "train")
        calibration = labeled_examples(packets, indexed, calibration_targets, "calibration")
        suite = fit_suite(training, calibration, plan)
        suite["input_artifacts"] = identities
        suite["source_sha256"] = {name: sha((HERE/name).read_bytes()) for name in ("critic.py", "critic_inference.py", "critic_data.py", "fit_critic.py")}
        write(args.out/"CRITICS.json", suite)
        critic_identity = sha((args.out/"CRITICS.json").read_bytes())
        primary = plan["primary_online_comparison"]["policies"][0]
        candidate_key = suite["selected"][primary]["candidate"]
        candidate = suite["candidates"][candidate_key]
        write(args.out/"ONLINE_GATE.json", {"schema": "hepta.ndu.online-conditional-moment-gate.v1", "family": primary,
              "candidate": candidate_key, "critic_sha256": critic_identity, "critic_plan_sha256": CRITIC_PLAN_SHA256,
              "method": candidate["method"], "variant": candidate["variant"], "eta": candidate["eta"],
              "regularization": candidate["regularization"], "features": plan["features"],
              "heads": {action: {"weights": data["weights"]} for action, data in candidate["heads"].items()},
              "token_budget": plan["token_budget"], "refinement_reservation": plan["refinement_reservation"],
              "log_moment_clips": plan["log_moment_clips"], "tie_rule": "strict comparison; equality stops",
              "arithmetic_source_sha256": suite["source_sha256"]["critic_inference.py"],
              "arithmetic_contract": ARITHMETIC, "sealed_targets_read": False})
        write(args.out/"CRITICS_FIXED_BEFORE_TEST_SCORING.json", {"critic_sha256": critic_identity,
              "critic_plan_sha256": identities["critic_plan"]["sha256"], "sealed_targets_read": False,
              "candidate_count": len(suite["candidates"]), "selected_family_count": len(suite["selected"]),
              "online_gate_sha256": sha((args.out/"ONLINE_GATE.json").read_bytes())})
    except Exception as error:
        write(args.out/"FITTING_FAILURE.json", {"type": type(error).__name__, "error": str(error),
              "input_artifacts": identities, "scientific_test_result_produced": False})
        raise


if __name__ == "__main__":
    main()
