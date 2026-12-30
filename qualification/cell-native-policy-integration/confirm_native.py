"""Fresh phase-152 evaluation of actual unchanged raw-input Cell inference."""

import argparse
import json
import math
from pathlib import Path
import time

import numpy as np

from producer import LocalHead, Q, learner, load_models, protocol, require, sha, write_json
from models import evaluate
from task import array_digest, episodes
from hepta_pred1.models import softmax
from experiment import metrics


def evaluate_frozen(config):
    from integration import verify_source, verify_candidates
    output, settings = Path(config["output"]), protocol()
    verify_source(config["source_freeze"])
    frozen = verify_candidates(output)
    development = config["development_only"]
    require(development == (config["source_freeze"]["boundary"] == "development-only") and
            frozen["development_only"] == development, "source/candidate freeze and evaluation mode differ")
    phase = settings["development_confirmation_phase"] if development else settings["confirmation_phase"]
    started = time.perf_counter()
    report = {"schema": "hepta.budgeted-native-confirmation.v1", "status": "STARTED",
        "phase": phase, "rows": settings["confirmation_rows"], "development_only": development,
        "protocol_sha256": sha(Path(__file__).parent / "PROTOCOL.json"),
        "candidate_freeze_sha256": sha(output / "CANDIDATES_FROZEN.json"),
        "learner": learner(), "native_calls_in_evaluation": 0, "source_freeze": config["source_freeze"]}
    write_json(output / "CONFIRMATION_START.json", report)
    try:
        models = load_models(config["artifact_root"])
        for name in ("mem", "pred"):
            models[name + "_candidate"] = load_models(output / ("producer-" + name))[name + "_candidate"]
        flat = json.loads((output / "producer-mem/FLAT_REFERENCE.json").read_text())
        theta = np.asarray(flat["parameters_q24"], dtype=np.float64) / Q
        models["flat_head"] = LocalHead(np.column_stack((-theta[:4] / 2, theta[:4] / 2)), np.asarray([-theta[4] / 2, theta[4] / 2]))
        data = episodes(settings["seed"], settings["family"], phase, settings["confirmation_rows"], settings["length"])
        raw_cues, labels = data["cue"], data["goal"]
        require(np.max(np.abs(raw_cues)) <= settings["feature_absolute_bound"], "confirmation feature domain differs")
        cell = models["mem_candidate"]
        raw_logits = cell._pool.predict_batch([(cell._invocation_cell(), list(raw_cues))])[0][0]
        represented = np.rint(raw_cues * Q) / Q
        represented_logits = cell._pool.predict_batch([(cell._invocation_cell(), list(represented))])[0][0]
        raw_probability, represented_probability = softmax(raw_logits), softmax(represented_logits)
        parent_logits = models["mem_parent"]._pool.predict_batch([(models["mem_parent"]._invocation_cell(), list(raw_cues))])[0][0]
        correct = np.argmax(raw_logits, axis=1) == labels
        parent_correct = np.argmax(parent_logits, axis=1) == labels
        native_loss = cell._cell.objective.loss_and_gradient(raw_logits, labels)[0]
        represented_loss = cell._cell.objective.loss_and_gradient(represented_logits, labels)[0]
        candidates = json.loads((output / "producer-mem/CANDIDATES.json").read_text())
        original_x = np.column_stack((raw_cues, np.ones(len(labels))))
        represented_x = np.column_stack((represented, np.ones(len(labels))))
        floating, floating_probabilities = {}, {}
        for name, x in (("float_original", original_x), ("float_quantized", represented_x)):
            floating[name], floating_probabilities[name], _ = metrics(candidates[name], x, labels)
        float_errors = {
            "actual_raw_vs_float_original": float(np.max(np.abs(raw_probability[:, 1] - floating_probabilities["float_original"]))),
            "represented_vs_float_quantized": float(np.max(np.abs(represented_probability[:, 1] - floating_probabilities["float_quantized"])))}
        input_probability_error = float(np.max(np.abs(raw_probability - represented_probability)))
        input_logit_error = float(np.max(np.abs((raw_logits[:, 1] - raw_logits[:, 0]) - (represented_logits[:, 1] - represented_logits[:, 0]))))
        arms, decisions = evaluate(models, data)
        encoder_error = float(np.max(np.abs(raw_probability - decisions["mem_probabilities"])))
        alpha = settings["alpha"] / settings["one_sided_inferential_claims"]
        accuracy_radius = math.sqrt(math.log(1 / alpha) / (2 * len(labels)))
        paired_radius = math.sqrt(2 * math.log(1 / alpha) / len(labels))
        head_gap = float(np.mean(correct.astype(float) - parent_correct))
        joint_radius = math.sqrt(2 * math.log(settings["original_joint_contrast_family"] / settings["alpha"]) / len(labels))
        require(joint_radius >= paired_radius, "joint confidence allocation became less conservative")
        contrasts = {}
        for control in ("mem_erased", "pred_reset"):
            gap = float(np.mean((decisions["action_joint"] == data["optimal_action"]).astype(float) - (decisions["action_" + control] == data["optimal_action"])))
            contrasts[control] = {"gap": gap, "radius": joint_radius, "lower_bound": gap - joint_radius}
        checks = {"head_empirical": float(np.mean(correct)) >= settings["native_empirical_accuracy_minimum"],
            "head_accuracy_bound": float(np.mean(correct)) - accuracy_radius > settings["native_accuracy_lower_bound_minimum"],
            "head_parent_gain": head_gap - paired_radius > settings["paired_head_improvement_minimum"],
            "float_probability": max(float_errors.values()) <= settings["maximum_float_probability_gap"],
            "float_loss": max(native_loss - floating["float_original"]["logloss"], represented_loss - floating["float_quantized"]["logloss"]) <= settings["maximum_float_logloss_increase"],
            "raw_representation": input_probability_error <= 4 / Q + 1e-12 and input_logit_error <= 16 / Q + 1e-12 and encoder_error <= 1e-12,
            "joint_accuracy": arms["joint"]["accuracy"] >= settings["joint_accuracy_minimum"],
            "joint_contrasts": all(item["lower_bound"] > settings["joint_paired_margin"] for item in contrasts.values()),
            "flat_equivalence": arms["diagnostics"]["flat_prediction_max_difference"] <= settings["flat_probability_tolerance"],
            "action_order": arms["diagnostics"]["candidate_order_mismatches"] == settings["action_order_mismatches"]}
        with (output / "CONFIRMATION_RAW.npz").open("xb") as stream:
            np.savez_compressed(stream, **data, **decisions, raw_goal_probabilities=raw_probability,
                represented_goal_probabilities=represented_probability,
                **{name + "_probability": value for name, value in floating_probabilities.items()})
        success = "PASS_DEVELOPMENT_RAW_HEAD_AND_FULL_COHORT" if development else "PASS_FRESH_RAW_HEAD_AND_FULL_COHORT"
        report.update(status=success if all(checks.values()) else "FAIL_FROZEN_GATES",
            criteria=checks, head={"accuracy": float(np.mean(correct)), "parent_accuracy": float(np.mean(parent_correct)),
                "logloss": native_loss, "accuracy_lower_bound": float(np.mean(correct)) - accuracy_radius,
                "paired_gain": head_gap, "paired_gain_lower_bound": head_gap - paired_radius},
            float_controls=floating, float_probability_differences=float_errors, full_cohort=arms, contrasts=contrasts,
            representation={"actual_raw_encoder_used": True, "raw_vs_represented_probability": input_probability_error,
                "raw_vs_represented_logit": input_logit_error, "actual_encoder_vs_head": encoder_error,
                "raw_vs_represented_decision_mismatches": int(np.sum(np.argmax(raw_logits, axis=1) != np.argmax(represented_logits, axis=1))),
                "minimum_raw_logit_margin": float(np.min(np.abs(raw_logits[:, 1] - raw_logits[:, 0])))},
            raw_sha256=sha(output / "CONFIRMATION_RAW.npz"), data_digest=array_digest(data),
            candidate_identities={name: models[name + "_candidate"].identity.digest for name in ("mem", "pred")},
            matched_flat_head="independent closed-loop integer reference of the NEW rule; original PRED flat control unchanged",
            auxiliary_prior_refit="original study head reused descriptively; not a new-rule prior-refit comparison",
            incumbent_rule_superiority_claim=False, candidate_files_unchanged=verify_candidates(output) == frozen)
        verify_source(config["source_freeze"])
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        write_json(output / "CONFIRMATION.json", report)
    require(all(report["criteria"].values()), "declared evaluation criteria failed; no substitution allowed")
    print(json.dumps({key: report[key] for key in ("status", "phase", "head", "criteria")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    evaluate_frozen(json.loads(parser.parse_args().config.read_text()))
