"""Check actual feature/outcome linkage independently of the fitted predictor."""

import argparse
import json
from pathlib import Path

from .model_heads import parameter_digest
from .model_protocol import digest, file_sha
from .software_tasks import cases, reference
from .software_backend import SoftwareBackend
from .software_runner import ARMS, predictions


def read_rows(root, name):
    path = root/name
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def check_record(row, operations, case):
    if row["split"] != case["split"] or row["source_group"] != case["source_group"] or row["context"] != case["public"]["context"]:
        return False
    feature = operations.get(row["feature_operation_id"])
    outcome = operations.get(row["outcome_operation_id"])
    if feature is None or outcome is None or feature["status"] != "completed" or outcome["status"] != "completed":
        return False
    if feature["kind"] != "model_features" or outcome["kind"] != "independent_software_execution":
        return False
    for record in (feature, outcome):
        context = record["context"]
        if context["case_id"] != row["task_id"] or context["split"] != row["split"] or context["source_group"] != row["source_group"]:
            return False
    evidence = digest(case["public"])
    observed = outcome["outcome"]
    expected = [{"value": reference(case["family"], case["parameters"], args)} for args in case["inputs"]]
    error = observed["observed"] != expected
    return (row["evidence_sha256"] == evidence == feature["evidence_sha256"] == observed["evidence_sha256"]
            and feature["view"] == case["public"]
            and feature["feature_sha256"] == digest(row["features"])
            and feature["feature_dimension"] == len(row["features"])
            and observed["task_id"] == row["task_id"]
            and observed["tests_sha256"] == digest(case["inputs"])
            and observed["expected_sha256"] == digest(expected)
            and observed["checked_cases"] == len(expected)
            and row["target"] == [float(error)]
            and observed["goal_error"] is error)


def audit(directory):
    root = Path(directory)
    plan = json.loads((root/"plan.json").read_text())
    if plan["schema"] != "hepta.software-model-protocol.v1" or plan["source_sha256"]["software_tasks.py"] != file_sha(Path(__file__).with_name("software_tasks.py")):
        raise ValueError("unsupported source-bound software task generator")
    all_cases = [case for split in ("train", "development", "confirmation") for case in cases(split, plan["groups"])]
    case_by_id = {case["task_id"]: case for case in all_cases}
    operation_rows = read_rows(root, "operations.jsonl")
    operations = {row["operation_id"]: row for row in operation_rows}
    features = [row for split in ("train", "development", "confirmation") for row in read_rows(root, split+"_features.jsonl")]
    observations = read_rows(root, "observations.jsonl")
    feature_by_id = {row["task_id"]: row for row in features}
    runtime = json.loads((root/"runtime_identity.json").read_text())
    backend = SoftwareBackend.__new__(SoftwareBackend)
    backend.identities, backend.runtime_identity = runtime["models"], runtime
    encoder_identity = backend.encoder_identity()
    result = {"unique_operation_ids": len(operations) == len(operation_rows),
              "complete_distinct_feature_roster": len(features) == len(case_by_id) == len({row["task_id"] for row in features}),
              "actual_feature_and_outcome_linkage": True, "independent_score_forwards": True,
              "exact_encoder_identity": all(row["encoder_identity"] == encoder_identity for row in features),
              "complete_observation_roster": len(observations) == len(case_by_id) == len({row["task_id"] for row in observations})}
    feature_ids, outcome_ids, vote_ids = set(), set(), set()
    for row in features:
        case = case_by_id.get(row["task_id"])
        valid = case is not None and check_record(row, operations, case)
        valid &= row["feature_operation_id"] not in feature_ids and row["outcome_operation_id"] not in outcome_ids
        feature_ids.add(row["feature_operation_id"])
        outcome_ids.add(row["outcome_operation_id"])
        result["actual_feature_and_outcome_linkage"] &= valid
    for row in observations:
        valid = row["task_id"] in case_by_id and set(row["scores"]) == {"qwen_neutral", "qwen_repeat", "qwen_auditor", "smol_neutral"}
        feature_row = feature_by_id.get(row["task_id"], {})
        valid &= bool(feature_row and {key: row[key] for key in feature_row} == feature_row)
        roster = {"qwen_neutral": ("qwen", "neutral"), "qwen_repeat": ("qwen", "neutral"),
                  "qwen_auditor": ("qwen", "auditor"), "smol_neutral": ("smol", "neutral")}
        for name, score in row["scores"].items():
            operation = operations.get(score["operation_id"])
            model, role = roster.get(name, (None, None))
            valid &= bool(operation and operation["kind"] == "model_score" and operation["status"] == "completed"
                          and operation["context"]["case_id"] == row["task_id"]
                          and operation["context"]["assessment"] == name
                          and operation["model"] == model and operation["role"] == role
                          and operation["base_sha256"] == score["base_sha256"] == runtime["models"][model]["base_sha256"]
                          and operation["evidence_sha256"] == row["evidence_sha256"]
                          and operation["view"] == case_by_id[row["task_id"]]["public"]
                          and digest(operation["prompt"]) == operation["prompt_sha256"] == score["prompt_sha256"]
                          and operation["score"] == score["score"] and score["operation_id"] not in vote_ids)
            vote_ids.add(score["operation_id"])
        result["independent_score_forwards"] &= valid
    heads = json.loads((root/"trained_heads.json").read_text()) if (root/"trained_heads.json").exists() else []
    training = [row for row in observations if row["split"] == "train"]
    result["actual_distinct_trained_heads"] = len(heads) == 3 and len({parameter_digest(head) for head in heads}) == 3
    result["training_source_binding"] = all(head["training_data_sha256"] == digest(training)
        and head["training_source_groups"] == sorted({row["source_group"] for row in training})
        and digest({key: value for key, value in head.items() if key != "adapter_sha256"}) == head["adapter_sha256"] for head in heads) and bool(heads)
    fits = [row for row in operation_rows if row["kind"] == "real_logistic_readout_fit" and row["status"] == "completed"]
    result["actual_fit_operation"] = len(fits) == 1 and fits[0]["parameter_sha256"] == [parameter_digest(head) for head in heads] and fits[0]["training_rows"] == len(training)
    development = [row for row in observations if row["split"] == "development"]
    calibration = json.loads((root/"calibration.json").read_text()) if (root/"calibration.json").exists() else {}
    seal = json.loads((root/"confirmation_seal.json").read_text()) if (root/"confirmation_seal.json").exists() else {}
    result["confirmation_seal_binding"] = bool(seal and seal["heads_sha256"] == digest(heads)
        and seal["calibration_sha256"] == digest(calibration) and seal["plan_sha256"] == digest(plan))
    expected_prior = (sum(row["target"][0] for row in training)+1)/(len(training)+2)
    result["training_only_prior"] = seal.get("prior") == expected_prior
    forecast = [predictions(row, heads, expected_prior, runtime["models"]["qwen"]["base_sha256"]) for row in development] if heads else []
    result["calibration_uses_development_only"] = set(calibration) == set(ARMS) and bool(forecast)
    for arm in calibration:
        expected_data = [[row[arm] for row in forecast], [row["target"][0] for row in development], [row["source_group"] for row in development]]
        result["calibration_uses_development_only"] &= calibration[arm]["data_sha256"] == digest(expected_data)
    def serial(operation):
        return int(operation["operation_id"].removeprefix("op/"))
    calibration_operations = [row for row in operation_rows if row["kind"] == "development_calibration" and row["status"] == "completed"]
    first_confirmation = [serial(row) for row in operation_rows if row["context"].get("split") == "confirmation"]
    last_training = [serial(row) for row in operation_rows if row["context"].get("split") == "train" and row["kind"] != "real_logistic_readout_fit"]
    result["source_order"] = bool(len(fits) == len(calibration_operations) == 1 and first_confirmation and last_training
                                  and max(last_training) < serial(fits[0]) < serial(calibration_operations[0]) < min(first_confirmation))
    counters = operation_rows[-1]["counters"] if operation_rows else {}
    expected_forwards = len(feature_ids)
    expected_tokens = 0
    for operation in operation_rows:
        if operation["status"] != "completed":
            continue
        if operation["kind"] == "model_features":
            expected_tokens += operation["prompt_tokens"]
        if operation["kind"] == "model_score":
            candidates = operation["candidate_token_ids"]
            single = all(len(ids) == 1 for ids in candidates)
            expected_forwards += 1 if single else len(candidates)
            expected_tokens += operation["prompt_tokens"] if single else sum(operation["prompt_tokens"]+len(ids)-1 for ids in candidates)
    result["complete_actual_inference_cost"] = counters == dict(assessments=len(feature_ids)+len(vote_ids),
        forward_passes=expected_forwards, input_tokens=expected_tokens)
    result["all_gates_pass"] = all(result.values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    arguments = parser.parse_args()
    result = audit(arguments.directory)
    print(json.dumps(result, sort_keys=True, indent=2))
    raise SystemExit(0 if result["all_gates_pass"] else 1)
