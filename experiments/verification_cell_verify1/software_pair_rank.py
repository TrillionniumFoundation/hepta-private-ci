"""Source-matched ranking objectives on previously executed training features.

This diagnostic never makes a relative ranking score an absolute error
probability. Original failed confirmation is now explicitly exposed development
data; no new confirmation or production permission is claimed here.
"""

import argparse
import copy
import itertools
import json
import math
from pathlib import Path
import time

import numpy as np

from .model_heads import parameter_digest
from .model_protocol import canonical, digest, file_sha
from .software_audit import check_record
from .software_pair_protocol import pair_cases, raw_score, selected_index
from .software_service import read_pinned, validate_bundle
from .software_tasks import SPLIT_SEEDS


CONFIG = dict(seeds=[17, 29], epochs=400, l2=0.002, initial_weight_scale=0.001,
              step="inverse training-only trace upper bound on logistic Hessian",
              normalization="unchanged original TRAIN-owned feature mean/scale; no new whitening")


def logit(head, feature):
    return head["bias"]+sum((x-m)/s*w for x, m, s, w in
        zip(feature, head["mean"], head["scale"], head["coefficients"]))


def rank_score(heads, feature):
    return sum(logit(head, feature) for head in heads)/len(heads)


def objective_rows(training, original, objective):
    mean, scale = np.asarray(original["mean"]), np.asarray(original["scale"])
    vectors = {row["task_id"]: (np.asarray(row["features"])-mean)/scale for row in training}
    groups = sorted({row["source_group"] for row in training})
    by_group = {group: sorted([row for row in training if row["source_group"] == group], key=lambda row: row["task_id"]) for group in groups}
    records = []
    if objective == "absolute_curvature":
        for row in training:
            records.append((vectors[row["task_id"]], row["target"][0], row["source_group"], [row["task_id"]]))
    else:
        for group in groups:
            peers = by_group[group]
            if objective == "rank_matched":
                pairs = itertools.combinations(peers, 2)
            elif objective == "rank_cross_group":
                family = group.split("/")[1]
                other = next(item for item in groups if item != group and item.split("/")[1] == family)
                good = [row for row in peers if row["target"] == [0.0]]
                bad = [row for row in by_group[other] if row["target"] == [1.0]]
                pairs = itertools.product(good, bad)
            else:
                raise ValueError("registered objective required")
            for left, right in pairs:
                if left["target"] == right["target"]:
                    continue
                records.append((vectors[left["task_id"]]-vectors[right["task_id"]],
                    float(left["target"][0] > right["target"][0]), group, [left["task_id"], right["task_id"]]))
    x = np.stack([row[0] for row in records])
    if objective == "absolute_curvature":
        x = np.column_stack([x, np.ones(len(x))])
    return x, np.asarray([row[1] for row in records]), records


def fit(training, bundle, objective):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    if bundle["heads"][0]["feature_count"] != 1024 or any(len(row["features"]) != 1024 or row["split"] != "train" for row in training):
        raise ValueError("exact original 1024-dimensional TRAIN feature basis required")
    x, y, records = objective_rows(training, bundle["heads"][0], objective)
    groups = sorted({row["source_group"] for row in training})
    heads, receipts = [], []
    penalty = np.full(x.shape[1], CONFIG["l2"])
    if objective == "absolute_curvature":
        penalty[-1] = 0.0
    for seed in CONFIG["seeds"]:
        rng = np.random.default_rng(seed)
        sampled = rng.choice(groups, len(groups), replace=True).tolist()
        weights = np.asarray([sampled.count(row[2]) for row in records], dtype=np.float64)
        weights /= weights.sum()
        w = rng.normal(0, CONFIG["initial_weight_scale"], x.shape[1])
        if objective == "absolute_curvature":
            w[-1] = 0.0
        lipschitz = 0.25*float(weights@(x*x).sum(axis=1))+float(penalty.max())
        step = 1/lipschitz
        losses = []
        for epoch in range(CONFIG["epochs"]+1):
            z = x@w
            loss = float(weights@(np.logaddexp(0, z)-y*z)+0.5*(penalty*w)@w)
            losses.append(loss)
            if epoch == CONFIG["epochs"]:
                break
            probability = np.exp(-np.logaddexp(0, -z))
            w -= step*(x.T@(weights*(probability-y))+penalty*w)
        head = dict(kind="trained_frozen_feature_logistic_readout", base_sha256=bundle["base_sha256"],
            seed=seed, objective=objective, training_data_sha256=digest(training),
            training_source_groups=groups, bootstrap_source_groups=sampled, feature_count=1024,
            mean=copy.deepcopy(bundle["heads"][0]["mean"]), scale=copy.deepcopy(bundle["heads"][0]["scale"]),
            coefficients=w[:1024].tolist(), bias=float(w[-1]) if objective == "absolute_curvature" else 0.0,
            base_weights_updated=False, config=CONFIG)
        head["parameters_sha256"] = parameter_digest(head)
        head["adapter_sha256"] = digest(head)
        heads.append(head)
        receipts.append(dict(seed=seed, objective_rows=len(records), source_groups=len(groups),
            source_program_labels=len(training), actual_gradient_steps=CONFIG["epochs"],
            training_only_hessian_trace_upper_bound=lipschitz, step_size=step,
            initial_loss=losses[0], final_loss=losses[-1],
            maximum_loss_increase=max(b-a for a, b in zip(losses, losses[1:])),
            matrix_vector_scalar_multiplications=2*CONFIG["epochs"]*x.size,
            full_loss_evaluations=len(losses), parameters_sha256=head["parameters_sha256"]))
    return heads, dict(objective=objective, fits=receipts, wall_ns=time.perf_counter_ns()-started,
        cpu_ns=time.process_time_ns()-cpu, actual_feature_forwards=0,
        design_array_bytes=x.nbytes+y.nbytes, source_relations_sha256=digest([row[3] for row in records]),
        source_relations=[row[3] for row in records], all_gradient_steps_monotone=all(row["maximum_loss_increase"] <= 1e-12 for row in receipts))


def evaluate(cohorts, bundle, candidates):
    result = {}
    for name, pairs in cohorts.items():
        report = {}
        for arm, heads in [("original_frozen", bundle["heads"]), *candidates.items()]:
            choices = []
            for pair in pairs:
                if arm in ("original_frozen", "absolute_curvature"):
                    scores = [raw_score({**bundle, "heads": heads}, row["features"]) for row in pair]
                else:
                    scores = [rank_score(heads, row["features"]) for row in pair]
                winner = min(range(2), key=lambda index: (scores[index], pair[index]["task_id"]))
                choices.append(dict(source_group=pair[0]["source_group"], family=pair[0]["source_group"].split("/")[-2],
                    task_ids=[row["task_id"] for row in pair], scores=scores, selected_index=winner,
                    goal_error=bool(pair[winner]["target"][0]), observed_targets=[row["target"][0] for row in pair]))
            report[arm] = dict(pairs=len(pairs), errors=sum(row["goal_error"] for row in choices),
                per_family={family: dict(pairs=sum(row["family"] == family for row in choices),
                    errors=sum(row["goal_error"] for row in choices if row["family"] == family))
                    for family in sorted({row["family"] for row in choices})}, choices=choices,
                absolute_calibration="NOT_QUALIFIED" if arm != "original_frozen" else "original selected-policy confirmation failed")
        result[name] = report
    return result


def run(pilot, checkpoint, checkpoint_sha, exposed, output):
    root, failed, out = Path(pilot), Path(exposed), Path(output)
    bundle = validate_bundle(read_pinned(checkpoint, checkpoint_sha))
    out.mkdir(parents=True, exist_ok=False)
    protocol = dict(schema="hepta.source-matched-ranking-development.v1", config=CONFIG,
        original_checkpoint_sha256=checkpoint_sha, encoder_identity=bundle["encoder_identity"],
        train_sha256=file_sha(root/"train_features.jsonl"), development_sha256=file_sha(root/"development_features.jsonl"),
        exposed_failed_observations_sha256=file_sha(failed/"observations.jsonl"),
        objectives=["absolute_curvature", "rank_matched", "rank_cross_group"],
        exposure="original DEV and failed selected-policy confirmation already exposed; descriptive development only",
        new_independent_cases=0, new_model_forwards=0, new_program_executions=0,
        source_sha256={name: file_sha(Path(__file__).with_name(name)) for name in
            ("software_pair_rank.py", "software_pair_protocol.py", "model_heads.py", "software_audit.py")},
        hypothesis="matched relative losses align training with selection; additive shared features cancel, but existing single-head linear ordering already has this cancellation",
        gates="only source, numerical optimization, and frozen-cost mechanism checks here; no deployment qualification")
    (out/"PROTOCOL.json").write_text(canonical(protocol)+"\n")
    training = [json.loads(line) for line in (root/"train_features.jsonl").read_text().splitlines()]
    dev = [json.loads(line) for line in (root/"development_features.jsonl").read_text().splitlines()]
    operations = {}
    wanted = {row[key] for row in training+dev for key in ("feature_operation_id", "outcome_operation_id")}
    with (root/"operations.jsonl").open() as stream:
        for line in stream:
            operation = json.loads(line)
            if operation["operation_id"] in wanted:
                operations[operation["operation_id"]] = operation
            if set(operations) == wanted:
                break
    from .software_tasks import cases
    cases_by_id = {case["task_id"]: case for split in ("train", "development") for case in cases(split, 2)}
    if (len(training) != 60 or len(dev) != 60 or any(not check_record(row, operations, cases_by_id[row["task_id"]]) for row in training+dev)
            or any(row["encoder_identity"] != bundle["encoder_identity"] for row in training+dev)):
        raise ValueError("original TRAIN/DEV real feature and outcome linkage failed")
    candidates, fitting = {}, []
    for objective in protocol["objectives"]:
        candidates[objective], receipt = fit(training, bundle, objective)
        fitting.append(receipt)
        (out/(objective+".json")).write_text(canonical(dict(heads=candidates[objective], receipt=receipt))+"\n")
    # Only after all fits complete are exposed diagnostic rows evaluated.
    dev_by_id = {row["task_id"]: row for row in dev}
    dev_pairs = [[dev_by_id[case["task_id"]] for case in pair] for pair in pair_cases(SPLIT_SEEDS["development"], 2, 16, "development")]
    old = [json.loads(line) for line in (failed/"observations.jsonl").read_text().splitlines()]
    failed_report = json.loads((failed/"QUALIFICATION.json").read_text())
    if failed_report["measurement_status"] != "HOLD" or file_sha(failed/"observations.jsonl") != failed_report["observations_sha256"]:
        raise ValueError("exact original failed panel required; not a replacement confirmation")
    exposed_groups = {}
    for row in old:
        exposed_groups.setdefault(row["source_group"], []).append({**row, "target": [row["target"]]})
    cohorts = dict(original_development=dev_pairs,
        exposed_failed_confirmation=[sorted(rows, key=lambda row: row["candidate_index"]) for rows in exposed_groups.values()])
    result = dict(schema="hepta.source-matched-ranking-development-result.v1", status="COMPLETED",
        protocol_sha256=file_sha(out/"PROTOCOL.json"), source_linkage_pass=True, fitting=fitting,
        evaluation=evaluate(cohorts, bundle, candidates), new_independent_cases=0, actual_feature_forwards=0,
        actual_program_executions=0, production_qualification="HOLD")
    (out/"RESULT.json").write_text(canonical(result)+"\n")
    print(canonical(dict(status=result["status"], fits=sum(len(item["fits"]) for item in fitting),
        results={cohort: {arm: {k: value[k] for k in ("pairs", "errors", "per_family")} for arm, value in arms.items()}
                 for cohort, arms in result["evaluation"].items()})))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("pilot", "checkpoint", "checkpoint-sha", "exposed", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    run(args.pilot, args.checkpoint, args.checkpoint_sha, args.exposed, args.output)
