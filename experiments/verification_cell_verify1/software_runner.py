"""Actual-model software risk learning; every outcome has an execution record."""

import argparse
import json
from pathlib import Path
import time
import traceback

from .model_protocol import Journal, MODELS, digest, file_sha
from .software_backend import SoftwareBackend
from .software_readouts import HEAD_CONFIG, CALIBRATION_CONFIG, binary_metrics, calibrate, fit_calibration, fit_readouts, readout_predictions
from .software_tasks import cases, execute


ARMS = ("single", "repeat_two", "roles_two", "heads_two", "bases_two", "prior")


def predictions(row, heads, prior, base):
    scores = row["scores"]
    fitted = readout_predictions(heads, row, base)
    return dict(single=scores["qwen_neutral"]["score"],
                repeat_two=(scores["qwen_neutral"]["score"]+scores["qwen_repeat"]["score"])/2,
                roles_two=(scores["qwen_neutral"]["score"]+scores["qwen_auditor"]["score"])/2,
                heads_two=sum(fitted[:2])/2,
                bases_two=(scores["qwen_neutral"]["score"]+scores["smol_neutral"]["score"])/2,
                prior=prior)


def observe(case, backend, journal):
    context = {"case_id": case["task_id"], "split": case["split"], "source_group": case["source_group"]}
    journal.append("case_attempts.jsonl", {**context, "status": "started"})
    feature = backend.features(case["public"], context)
    scores = {}
    for name, model, role in (("qwen_neutral", "qwen", "neutral"), ("qwen_repeat", "qwen", "neutral"),
                              ("qwen_auditor", "qwen", "auditor"), ("smol_neutral", "smol", "neutral")):
        scores[name] = backend.score(model, role, case["public"], {**context, "assessment": name})
    with journal.operation("independent_software_execution", context) as operation:
        outcome = execute(case)
        operation["outcome"] = outcome
    row = dict(schema="hepta.software-feature.v1", task_id=case["task_id"], source_group=case["source_group"],
               split=case["split"], context=case["public"]["context"], encoder_identity=backend.encoder_identity(),
               feature_operation_id=feature["operation_id"], evidence_sha256=digest(case["public"]),
               features=feature["values"], target=[float(outcome["goal_error"])], outcome_operation_id=operation["operation_id"])
    journal.append(case["split"]+"_features.jsonl", row)
    extended = {**row, "scores": scores, "outcome": outcome}
    journal.append("observations.jsonl", extended)
    journal.append("case_attempts.jsonl", {**context, "status": "completed"})
    if journal.counters["assessments"] % 50 == 0:
        print(json.dumps(dict(phase="software_cases_progress", split=case["split"], counters=journal.counters)), flush=True)
    return extended


def summaries(rows, heads, calibration, prior, base):
    targets = [row["target"][0] for row in rows]
    forecast = [predictions(row, heads, prior, base) for row in rows]
    result = {}
    for arm in ARMS:
        raw = [row[arm] for row in forecast]
        calibrated = [calibrate(calibration[arm], score) for score in raw]
        winners = []
        for group in sorted({row["source_group"] for row in rows}):
            indices = [index for index, row in enumerate(rows) if row["source_group"] == group]
            chosen = min(indices, key=lambda index: (calibrated[index], rows[index]["task_id"]))
            winners.append(dict(source_group=group, task_id=rows[chosen]["task_id"], goal_error=bool(targets[chosen])))
        result[arm] = dict(raw=binary_metrics(raw, targets), calibrated=binary_metrics(calibrated, targets),
                           ranked_choice_errors=sum(row["goal_error"] for row in winners), ranked_choices=len(winners), choices=winners)
    overlaps = {}
    members = ("qwen_neutral", "qwen_repeat", "qwen_auditor", "smol_neutral")
    for index, first in enumerate(members):
        for second in members[index+1:]:
            errors = [((row["scores"][first]["score"] >= 0.5) != bool(row["target"][0]),
                       (row["scores"][second]["score"] >= 0.5) != bool(row["target"][0])) for row in rows]
            overlaps[first+"/"+second] = dict(n=len(errors), first_errors=sum(a for a, _ in errors),
                second_errors=sum(b for _, b in errors), joint_errors=sum(a and b for a, b in errors),
                disagreement=sum(a != b for a, b in errors))
    return dict(arms=result, actual_error_overlap=overlaps)


def run(output, asset_manifest, asset_sha, *, device="cpu", groups=2):
    if groups not in (1, 2):
        raise ValueError("the software pilot fixes one or two groups per family and split")
    roster = {split: cases(split, groups) for split in ("train", "development", "confirmation")}
    limits = dict(assessments=900, forward_passes=1800, input_tokens=600000, prompt_tokens=512, elapsed_seconds=3300)
    plan = dict(schema="hepta.software-model-protocol.v1", models=MODELS, device=device, groups=groups,
                source_sha256={p.name: file_sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
                head_training=HEAD_CONFIG, calibration=CALIBRATION_CONFIG, limits=limits,
                training_order=["train", "development", "confirmation"],
                cases={split: [dict(task_id=c["task_id"], source_group=c["source_group"], evidence_sha256=digest(c["public"])) for c in panel] for split, panel in roster.items()},
                model_input="public specification and source only", outcome="observed independent hidden-suite mismatch",
                declared_prevalence="four mutated programs and one reference-equivalent program per source group; all labels observed",
                ensemble_feature_reuse="heads_two shares one measured encoder feature; numerical heads are not independent evidence",
                ranking="offline predictions with observed program outcomes; online selected-action execution is a separate next stage",
                asset_manifest_sha256=asset_sha)
    journal = Journal(output, plan, limits=limits)
    result = dict(status="STARTED", planned_cases=sum(len(panel) for panel in roster.values()), observed_cases=0)
    started = time.perf_counter()
    try:
        backend = SoftwareBackend(journal, asset_manifest, asset_sha, device=device)
        base = backend.identities["qwen"]["base_sha256"]
        training = [observe(case, backend, journal) for case in roster["train"]]
        result["observed_cases"] += len(training)
        with journal.operation("real_logistic_readout_fit", {"split": "train"}) as operation:
            heads = fit_readouts(training, base)
            prior = (sum(row["target"][0] for row in training)+1)/(len(training)+2)
            journal.write("trained_heads.json", heads)
            operation.update(parameter_sha256=[head["parameters_sha256"] for head in heads], training_rows=len(training))
        development = [observe(case, backend, journal) for case in roster["development"]]
        result["observed_cases"] += len(development)
        forecasts = [predictions(row, heads, prior, base) for row in development]
        with journal.operation("development_calibration", {"split": "development"}) as operation:
            calibration = {arm: fit_calibration([row[arm] for row in forecasts], [row["target"][0] for row in development],
                                                [row["source_group"] for row in development]) for arm in ARMS}
            journal.write("calibration.json", calibration)
            operation["mapping_sha256"] = {arm: mapping["sha256"] for arm, mapping in calibration.items()}
        # Reopen exact saved parameters before any confirmation observations.
        cold_heads = json.loads((journal.directory/"trained_heads.json").read_text())
        cold_calibration = json.loads((journal.directory/"calibration.json").read_text())
        if digest(cold_heads) != digest(heads) or digest(cold_calibration) != digest(calibration):
            raise RuntimeError("cold numerical parameter identity changed")
        journal.write("confirmation_seal.json", dict(heads_sha256=digest(cold_heads), calibration_sha256=digest(cold_calibration),
                                                      prior=prior, plan_sha256=digest(plan)))
        confirmation = [observe(case, backend, journal) for case in roster["confirmation"]]
        result["observed_cases"] += len(confirmation)
        result.update(status="COMPLETED", development=summaries(development, heads, calibration, prior, base),
                      confirmation=summaries(confirmation, cold_heads, cold_calibration, prior, base),
                      encoder_identity=backend.encoder_identity(), parameter_sha256=[head["parameters_sha256"] for head in cold_heads])
    except BaseException as error:
        result.update(status="FAILED", error={"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()})
        journal.append("failures.jsonl", result["error"])
    finally:
        attempts_path = journal.directory/"case_attempts.jsonl"
        attempts = [json.loads(line) for line in attempts_path.read_text().splitlines()] if attempts_path.exists() else []
        started_cases = {row["case_id"] for row in attempts if row["status"] == "started"}
        completed_cases = {row["case_id"] for row in attempts if row["status"] == "completed"}
        result.update(observed_cases=len(completed_cases), attempted_cases=len(started_cases),
                      failed_cases=len(started_cases-completed_cases), not_run_cases=result["planned_cases"]-len(started_cases))
        result.update(counters=journal.counters, wall_seconds=time.perf_counter()-started)
        journal.write("result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--asset-manifest", required=True)
    parser.add_argument("--asset-sha", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    arguments = parser.parse_args()
    result = run(arguments.output, arguments.asset_manifest, arguments.asset_sha, device=arguments.device)
    print(json.dumps({key: result[key] for key in ("status", "planned_cases", "observed_cases", "counters", "wall_seconds")}))
    raise SystemExit(0 if result["status"] == "COMPLETED" else 1)
