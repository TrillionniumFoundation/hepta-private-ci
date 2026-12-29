"""Historical development observations; no checkpoint selection or new holdout claim."""
import math

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import PATHS
from .attempt import NaturalAttempt
from .config import DIMENSION, STEP_FEE


def mean(values):
    values = list(values)
    return math.fsum(values) / len(values)


def group_summary(rows, field):
    by_group = {}
    for row in rows:
        by_group.setdefault(row["context"], []).append(row[field])
    groups = [{"context": key, "value": mean(values), "requests": len(values)}
              for key, values in sorted(by_group.items())]
    if len(groups) != 8 or any(row["requests"] != 4 for row in groups):
        raise ValueError("evaluation_group_domain")
    return {"mean": mean(row["value"] for row in groups), "groups": groups,
            "number_of_original_context_groups": 8, "requests": 32,
            "independence_claim": False, "fresh_holdout": False}


def deploy(rows, arm, fixed_path):
    for row in rows:
        if arm == "fixed_mu_supervised":
            path = PATHS[fixed_path]
            row["deployed_ndu"] = row["fixed_path_values"][fixed_path]
            row["deployed_mse"] = row["path_hidden_mse"][fixed_path]
            row["deployed_loss"] = row["path_bounded_loss"][fixed_path]
            row["deployed_fee"] = STEP_FEE * len(path)
            row["deployed_stop_depth"] = [float(len(path) == k) for k in range(3)]
            row["deployed_refines_by_modality"] = [path.count(m) for m in range(4)]
            row["deployed_modality_mse"] = [None if m == row["observed_mode"] else row["path_modality_mse"][fixed_path][m] for m in range(4)]
        else:
            row["deployed_ndu"] = row["ndu_policy"]
            row["deployed_mse"] = row["policy_hidden_mse"]
            row["deployed_loss"] = row["policy_bounded_loss"]
            row["deployed_fee"] = row["expected_fee"]
            row["deployed_stop_depth"] = row["stop_depth_probabilities"]
            row["deployed_refines_by_modality"] = row["expected_refinements_by_modality"]
            row["deployed_modality_mse"] = row["per_hidden_modality_mse"]


def evaluate_model(model, arm, bank, budget, writer, state, label):
    """One fixed train pass then one historical-eval pass, without backward."""
    signatures, observations, repeats = {}, {}, []
    fixed_path = None
    for split in ("train", "eval"):
        collected = []
        for batch, requests in enumerate(bank.batches(split)):
            name = f"{label}-{split}-{batch}"
            attempt = NaturalAttempt(model, arm, requests, budget, name)
            state["attempt"] = attempt
            attempt.capture()
            attempt.value()
            attempt.finish_evaluation()
            report = attempt.report()
            budget.add("attempt_records", 1)
            writer.json(name + ".json", report, maximum=81920)
            for identity in report["public_policy_signatures"]:
                key, signature = identity["public_root"], identity["policy_signature"]
                if key in signatures:
                    if signature != signatures[key]:
                        raise ValueError("same_public_root_different_policy")
                    repeats.append(key)
                else:
                    signatures[key] = signature
            collected.extend(report["rows"])
            state["attempt"] = None
        if split == "train" and arm == "fixed_mu_supervised":
            scores = [mean(row["fixed_path_values"][j] for row in collected) for j in range(21)]
            fixed_path = max(range(21), key=lambda j: (scores[j], -j))
        deploy(collected, arm, fixed_path)
        observations[split] = {"rows": collected,
            "ndu": group_summary(collected, "deployed_ndu"),
            "hidden_mse": group_summary(collected, "deployed_mse"),
            "bounded_loss": group_summary(collected, "deployed_loss"),
            "fee": group_summary(collected, "deployed_fee"),
            "mean_stop_depth": [mean(row["deployed_stop_depth"][k] for row in collected) for k in range(3)],
            "mean_refines_by_modality": [mean(row["deployed_refines_by_modality"][m] for row in collected) for m in range(4)],
            "mean_hidden_modality_mse": [mean(row["deployed_modality_mse"][m] for row in collected if row["deployed_modality_mse"][m] is not None) for m in range(4)],
            "greedy_minus_actor_ndu": mean(row["greedy_actor_ndu"] - row["ndu_policy"] for row in collected),
            "leafwise_flow_minus_conditional_flow": mean(row["leafwise_flow_mean"] - row["ndu_policy"] for row in collected)}
    if len(signatures) != 63 or len(repeats) != 1:
        raise ValueError("cross_split_public_root_identity_count")
    result = {"label": label, "arm": arm, "data_role": "historical_development",
        "splits": observations, "same_parameter_public_root_repeats": repeats,
        "fixed_global_path": None if fixed_path is None else list(PATHS[fixed_path]),
        "fixed_global_path_index": fixed_path,
        "path_selection_data": "train-only, final weights" if fixed_path is not None else None}
    writer.json(label + "-evaluation.json", result, maximum=512000)
    return result


def mean_feature_baseline(bank):
    """No model entry: one training-only mean vector per output modality."""
    train = [context for context in bank.contexts if context.split == "train"]
    centers = tuple(tuple(math.fsum(c.values[m][d] for c in train) / 8.0
                          for d in range(DIMENSION)) for m in range(4))
    result = {"model_entries": 0, "fit_coordinates": 4 * DIMENSION,
              "fit_scalar_terms": 8 * 4 * DIMENSION,
              "evaluation_squared_error_cells": 64 * 4 * DIMENSION, "splits": {}}
    for split in ("train", "eval"):
        rows = []
        for context, observed in bank.requests(split):
            mode_errors = [math.fsum((x - y)**2 for x, y in zip(centers[m], context.values[m])) / DIMENSION for m in range(4)]
            error = math.fsum(mode_errors[m] for m in range(4) if m != observed) / 3.0
            scaled = DIMENSION * error
            rows.append({"context": context.index, "observed_mode": observed,
                         "deployed_ndu": -scaled / (1.0 + scaled), "deployed_mse": error})
        result["splits"][split] = {"rows": rows, "ndu": group_summary(rows, "deployed_ndu"),
                                    "hidden_mse": group_summary(rows, "deployed_mse")}
    return result
