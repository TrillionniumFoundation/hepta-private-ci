"""Finite held-out measurements for native policy qualification.

Fitted-development ECE is never relabelled as independent calibration evidence.
Feature-distance exceedances on valid programs are not an OOD false-acceptance
rate. This file records the latter as unmeasured instead of manufacturing zero.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from .model_protocol import digest, file_sha
from .software_audit import audit, read_rows
from .software_readouts import binary_metrics, calibrate
from .software_runner import predictions


def reliability(scores, targets):
    groups = [[] for _ in range(10)]
    for score, target in zip(scores, targets):
        if not math.isfinite(score) or not 0 <= score <= 1 or target not in (0, 1):
            raise ValueError("actual finite binary forecasts required")
        groups[min(9, int(score*10))].append((score, target))
    result, total = [], len(scores)
    if not total or total != len(targets):
        raise ValueError("aligned nonempty qualification observations required")
    ece = 0.0
    for index, observations in enumerate(groups):
        n = len(observations)
        predicted = sum(p for p, _ in observations)/n if n else None
        observed = sum(y for _, y in observations)/n if n else None
        if n:
            ece += n/total*abs(predicted-observed)
        result.append(dict(lower=index/10, upper=(index+1)/10, count=n,
                           mean_predicted_error=predicted, observed_error_frequency=observed))
    return dict(ece=ece, measured_ece_ppm=round(ece*1_000_000), bins=result)


def qualify(directory, output):
    root = Path(directory)
    checked = audit(root)
    if not checked["all_gates_pass"]:
        raise ValueError("original actual-model source audit failed")
    rows = read_rows(root, "observations.jsonl")
    training = [row for row in rows if row["split"] == "train"]
    held = [row for row in rows if row["split"] == "confirmation"]
    heads = json.loads((root/"trained_heads.json").read_text())
    mappings = json.loads((root/"calibration.json").read_text())
    seal = json.loads((root/"confirmation_seal.json").read_text())
    base = heads[0]["base_sha256"]
    scores = [calibrate(mappings["heads_two"], predictions(row, heads, seal["prior"], base)["heads_two"]) for row in held]
    targets = [row["target"][0] for row in held]
    groups = sorted({row["source_group"] for row in held})
    by_group, chosen = [], []
    for group in groups:
        indices = [i for i, row in enumerate(held) if row["source_group"] == group]
        winner = min(indices, key=lambda i: (scores[i], held[i]["task_id"]))
        by_group.append(dict(source_group=group, n=len(indices),
            brier=sum((scores[i]-targets[i])**2 for i in indices)/len(indices),
            mean_signed_error=sum(scores[i]-targets[i] for i in indices)/len(indices)))
        chosen.append(dict(source_group=group, task_id=held[winner]["task_id"] ,
                           estimated_success=1-scores[winner], actual_success=not bool(targets[winner])))
    width = heads[0]["feature_count"]
    center = np.asarray(heads[0]["mean"])
    scale = np.asarray(heads[0]["scale"])/math.sqrt(width)
    distance = lambda panel: np.sqrt(np.mean(((np.asarray([row["features"] for row in panel])-center)/scale)**2, axis=1))
    train_distance, held_distance = distance(training), distance(held)
    threshold = float(np.quantile(train_distance, 0.99))
    epsilon = math.sqrt(math.log(1/0.05)/(2*len(groups)))
    brier = sum(row["brier"] for row in by_group)/len(groups)
    context_groups = {context: len({row["source_group"] for row in held if row["context"] == context})
                      for context in ("numeric", "sequence", "text")}
    prior_scores = [seal["prior"]]*len(held)
    execution_result = json.loads((root/"result.json").read_text())
    result = dict(schema="hepta.software-finite-qualification.v1", status="FINITE_MEASUREMENTS",
        scope="sealed controlled software tasks; no production or general OOD certificate",
        checkpoint_bindings=dict(heads_sha256=seal["heads_sha256"], calibration_sha256=seal["calibration_sha256"],
                                 plan_sha256=seal["plan_sha256"], encoder_identity=held[0]["encoder_identity"],
                                 exported_readout_parameter_sha256=[head["parameters_sha256"] for head in heads[:2]],
                                 exported_calibration_mapping_sha256=mappings["heads_two"]["sha256"]),
        observations_sha256=digest(held), original_operations_sha256=file_sha(root/"operations.jsonl"),
        original_audit=checked, heldout_rows=len(held), source_groups=len(groups),
        source_groups_per_context=context_groups,
        observation_status={key: execution_result[key] for key in
                            ("planned_cases", "observed_cases", "attempted_cases", "failed_cases", "not_run_cases")},
        training_prior_baseline=dict(score=seal["prior"], source="training only; independently checked against the original seal",
                                     confirmation_metrics=binary_metrics(prior_scores, targets)),
        calibration=dict(panel="confirmation only; never fitted or used to select these parameters",
                         **reliability(scores, targets), metrics=binary_metrics(scores, targets)),
        per_source_group=by_group, actual_ranked_choices=chosen,
        uncertainty=dict(unit="source group, not five correlated candidate programs",
            iid_binomial_certificate=False, ece_statistical_certificate=False,
            conditional_hoeffding_brier_upper_95=min(1.0, brier+epsilon),
            required_assumptions="independent bounded group observations from the declared target mixture; not established for unrestricted software",
            description="conditional concentration diagnostic only; finite fixture families do not establish universal generalization"),
        domain_distance=dict(definition="RMS train-standardized original features; not a probability",
            training_quantile=0.99, threshold=threshold, heldout_valid_exceedances=int((held_distance>threshold).sum()),
            heldout_rows=len(held)),
        semantic_ood=dict(status="NOT_MEASURED", measured_false_acceptance_ppm=None,
                          reason="no independently labelled out-of-domain population was executed"))
    with Path(output).open("x") as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    parser.add_argument("output")
    args = parser.parse_args()
    result = qualify(args.directory, args.output)
    print(json.dumps(dict(status=result["status"], heldout_rows=result["heldout_rows"],
                         measured_ece_ppm=result["calibration"]["measured_ece_ppm"], semantic_ood=result["semantic_ood"])))
