"""Prospective behavior sampling around the original registered effect owner.

Prepare performs no effect. The native owner must authorize and execute exactly
the selected action through its existing FinalUse path. Observe consumes that
original actor result; these Python records confer no native authority, fold
independence, policy qualification, or adoption permission.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

from .model_protocol import canonical, digest, file_sha
from .software_action import ACTION_SCHEMA, load_workload, resolve_candidate
from .software_alpha import observation_contract
from .software_service import identifier, unique_object, validate_request
from .software_tasks import reference


REQUEST_SCHEMA = "hepta.prospective-program-request.v1"
PREPARED_SCHEMA = "hepta.prospective-program-prepared.v1"
OBSERVATION_SCHEMA = "hepta.prospective-program-observation.v1"
OWNER_FIELDS = {"principal_id", "fold_id", "window_id", "episode_id", "objective_id"}


def sha(value):
    if (type(value) is not str or len(value) != 64 or value == "0"*64
            or any(character not in "0123456789abcdef" for character in value)):
        raise ValueError("nonzero exact SHA256 required")
    return value


def read_document(path, expected):
    with Path(path).open("rb") as stream:
        raw = stream.read(1024*1024+1)
    if len(raw) > 1024*1024 or hashlib.sha256(raw).hexdigest() != sha(expected):
        raise ValueError("bounded original document SHA differs")
    value = json.loads(raw, object_pairs_hook=unique_object)
    canonical(value)
    return value


def write_once(path, value):
    with Path(path).open("x") as stream:
        stream.write(canonical(value)+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    return file_sha(path)


def validate_policies(request, public):
    fields = {"schema", "run_id", "action_id", "workload_episode_id", "owner_context", "policies"}
    if type(request) is not dict or set(request) != fields or request["schema"] != REQUEST_SCHEMA:
        raise ValueError("strict prospective request without a caller-selected action required")
    if (any(not identifier(request[key]) for key in ("run_id", "action_id", "workload_episode_id"))
            or type(request["owner_context"]) is not dict or set(request["owner_context"]) != OWNER_FIELDS
            or any(not identifier(value) for value in request["owner_context"].values())):
        raise ValueError("native owner must supply its actual run/episode/fold/window identities")
    validate_request(public)
    if type(request["policies"]) is not dict or set(request["policies"]) != {"baseline", "candidate"}:
        raise ValueError("both predecision policy distributions required")
    ids = [candidate["candidate_id"] for candidate in public["candidates"]]
    for policy in request["policies"].values():
        if (type(policy) is not dict or set(policy) != {"policy_id", "source_sha256", "artifact_sha256",
                "public_request_sha256", "candidate_ids", "action_probabilities"}
                or not identifier(policy["policy_id"]) or policy["candidate_ids"] != ids
                or policy["public_request_sha256"] != digest(public)):
            raise ValueError("policy must bind the same exact ordered public candidates")
        sha(policy["source_sha256"])
        sha(policy["artifact_sha256"])
        probabilities = policy["action_probabilities"]
        if (type(probabilities) is not list or len(probabilities) != 2
                or any(type(value) not in (int, float) or not math.isfinite(value)
                       or not 0 <= value <= 1 for value in probabilities)
                or math.fsum(probabilities) != 1.0):
            raise ValueError("two finite action probabilities summing exactly to one required")
    return ids


def prepare_behavior(workload_path, workload_sha, request, directory):
    workload = load_workload(workload_path, workload_sha)
    episodes = [row for row in workload["episodes"] if row["episode_id"] == request.get("workload_episode_id")]
    if len(episodes) != 1:
        raise ValueError("original registered workload episode required")
    public = episodes[0]["public_request"]
    ids = validate_policies(request, public)
    root = Path(directory)
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    request_sha = write_once(root/"REQUEST.json", request)
    began = time.time_ns()
    # The caller supplies neither the random bytes nor a selected action.
    # Uniform bytes -> parity is exactly a Bernoulli(1/2) design.
    random_bytes = os.urandom(8)
    value = int.from_bytes(random_bytes, "little")
    chosen = value & 1
    sample = dict(schema="hepta.prospective-behavior-sample.v1", request_sha256=request_sha,
        generator="os.urandom", random_bytes_hex=random_bytes.hex(), u64_le=value,
        rule="u64_le & 1", chosen_index=chosen, behavior_probabilities=[.5, .5],
        behavior_probability=.5, started_unix_ns=began, sampled_unix_ns=time.time_ns())
    sample_sha = write_once(root/"SAMPLE.json", sample)
    prepared = dict(schema=PREPARED_SCHEMA, request=request, request_sha256=request_sha,
        workload_sha256=workload_sha, public_request=public, public_request_sha256=digest(public),
        sample=sample, sample_sha256=sample_sha, chosen_index=chosen, chosen_candidate_id=ids[chosen],
        chosen_public_sha256=digest(public["candidates"][chosen]["view"]),
        policy_sha256={role: digest(policy) for role, policy in request["policies"].items()},
        source_sha256={path.name: file_sha(path) for path in sorted(Path(__file__).parent.glob("*.py"))},
        prepared_unix_ns=time.time_ns(), actual_program_attempts=0, outcome_labels_consumed=0,
        owner_identity_status="ASSERTED_BY_CALLER_REQUIRES_NATIVE_OWNER_BINDING",
        policy_provenance_status="REQUIRES_ORIGINAL_NATIVE_PREDECISION_POLICY_EVIDENCE",
        effect_authority=False, adoption_status="NO_ADOPTION")
    prepared_sha = write_once(root/"PREPARED.json", prepared)
    return dict(prepared_sha256=prepared_sha, chosen_candidate_id=prepared["chosen_candidate_id"],
        chosen_public_sha256=prepared["chosen_public_sha256"], behavior_probability=.5,
        sample_sha256=sample_sha, actual_program_attempts=0, effect_authority=False)


def read_prepared(path, expected_sha):
    prepared = read_document(path, expected_sha)
    if prepared["schema"] != PREPARED_SCHEMA or prepared["effect_authority"] is not False:
        raise ValueError("unprivileged prospective preparation required")
    for name, expected in prepared["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != expected:
            raise ValueError("prospective source changed after the actual draw")
    request, public, sample = prepared["request"], prepared["public_request"], prepared["sample"]
    ids = validate_policies(request, public)
    if (read_document(Path(path).with_name("REQUEST.json"), prepared["request_sha256"]) != request
            or read_document(Path(path).with_name("SAMPLE.json"), prepared["sample_sha256"]) != sample):
        raise ValueError("original predecision request or entropy record differs")
    random_bytes = bytes.fromhex(sample["random_bytes_hex"])
    value = int.from_bytes(random_bytes, "little")
    chosen = value & 1
    if (len(random_bytes) != 8 or sample["generator"] != "os.urandom" or sample["u64_le"] != value
            or sample["rule"] != "u64_le & 1" or sample["chosen_index"] != chosen
            or sample["behavior_probabilities"] != [.5, .5] or sample["behavior_probability"] != .5
            or sample["request_sha256"] != prepared["request_sha256"]
            or prepared["chosen_index"] != chosen or prepared["chosen_candidate_id"] != ids[chosen]
            or prepared["chosen_public_sha256"] != digest(public["candidates"][chosen]["view"])
            or prepared["public_request_sha256"] != digest(public)
            or prepared["policy_sha256"] != {role: digest(policy) for role, policy in request["policies"].items()}
            or not sample["started_unix_ns"] <= sample["sampled_unix_ns"] <= prepared["prepared_unix_ns"]
            or prepared["actual_program_attempts"] != 0 or prepared["outcome_labels_consumed"] != 0):
        raise ValueError("draw, timing, behavior probability or frozen policy evidence differs")
    return prepared


def observe_behavior(prepared_path, prepared_sha, workload_path, workload_sha,
                     actor_directory, actor_request_sha, actor_result_sha, output):
    prepared = read_prepared(prepared_path, prepared_sha)
    if prepared["workload_sha256"] != workload_sha:
        raise ValueError("original predecision workload changed")
    request = read_document(Path(actor_directory)/"request.json", actor_request_sha)
    result = read_document(Path(actor_directory)/"result.json", actor_result_sha)
    original = prepared["request"]
    expected_request = dict(schema=ACTION_SCHEMA, run_id=original["run_id"], action_id=original["action_id"],
        episode_id=original["workload_episode_id"], candidate_id=prepared["chosen_candidate_id"],
        public_evidence_sha256=prepared["chosen_public_sha256"], policy_receipt_sha256=request.get("policy_receipt_sha256"))
    if request != expected_request:
        raise ValueError("actor did not execute the originally sampled action")
    workload = load_workload(workload_path, workload_sha)
    case = resolve_candidate(workload, request)
    fields = ("run_id", "action_id", "episode_id", "candidate_id", "public_evidence_sha256", "policy_receipt_sha256")
    if (result["schema"] != "hepta.registered-software-action-result.v1"
            or result["request_sha256"] != digest(request) or result["workload_sha256"] != workload_sha
            or any(result[key] != request[key] for key in fields) or result["child_attempts"] != 1):
        raise ValueError("original registered actor lineage or spent attempt differs")
    index = prepared["chosen_index"]
    observed = dict(schema=OBSERVATION_SCHEMA, prepared_sha256=prepared_sha,
        actor_request_sha256=actor_request_sha, actor_result_sha256=actor_result_sha,
        actual_program_attempts=1, completed_qualified_outcomes=0, chosen_index=index,
        chosen_candidate_id=prepared["chosen_candidate_id"], behavior_probability=.5,
        targets=[None, None], ope_rows=[], observed_unix_ns=time.time_ns(),
        owner_context=original["owner_context"], run_id=original["run_id"], action_id=original["action_id"],
        authority=False, adoption_status="NO_ADOPTION", native_folds_or_future_windows_certified=False)
    valid = result["status"] == "COMPLETED" and result["completed_observations"] == 1
    domain = observation_contract(result.get("outcome", {}))
    if valid and domain["status"] == "OBSERVED_IN_CONTRACT":
        outcome = result["outcome"]
        expected = [{"value": reference(case["family"], case["parameters"], arguments)} for arguments in case["inputs"]]
        goal_error = outcome["returncode"] != 0 or outcome["observed"] != expected
        if (outcome["task_id"] != case["task_id"] or outcome["evidence_sha256"] != digest(case["public"])
                or outcome["tests_sha256"] != digest(case["inputs"]) or outcome["expected_sha256"] != digest(expected)
                or outcome["checked_cases"] != len(expected) or outcome["goal_error"] is not goal_error
                or outcome["operation_id"] != digest({key: value for key, value in outcome.items() if key != "operation_id"})):
            raise ValueError("selected registered outcome differs from independent source/test/reference replay")
        if result["verdict"] != ("FAIL" if goal_error else "PASS"):
            raise ValueError("original actor verdict differs from its independent outcome")
        observed["targets"][index] = goal_error
        for role, policy in original["policies"].items():
            observed["ope_rows"].append(dict(policy_role=role, policy_id=policy["policy_id"],
                policy_sha256=prepared["policy_sha256"][role], policy_source_sha256=policy["source_sha256"],
                policy_artifact_sha256=policy["artifact_sha256"], chosen_candidate_id=prepared["chosen_candidate_id"],
                public_evidence_sha256=prepared["chosen_public_sha256"], outcome_operation_id=result["outcome"]["operation_id"],
                behavior_probability=.5, evaluation_probability=policy["action_probabilities"][index],
                observed_goal_error=goal_error, observed_reward=0.0 if goal_error else 1.0,
                reward_definition="one_minus_actual_selected_program_goal_error"))
        observed.update(status="OBSERVED_CHOSEN_ONLY", completed_qualified_outcomes=1)
    else:
        observed.update(status="HOLD_NO_QUALIFIED_OUTCOME", actor_status=result["status"], observation_contract=domain)
    observed["observation_sha256"] = digest(observed)
    write_once(output, observed)
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    for name in ("workload", "workload-sha", "directory"):
        prepare.add_argument("--"+name, required=True)
    observe = commands.add_parser("observe")
    for name in ("prepared", "prepared-sha", "workload", "workload-sha", "actor-directory", "actor-request-sha", "actor-result-sha", "output"):
        observe.add_argument("--"+name, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("bounded prospective policy request required")
        request = json.loads(raw, object_pairs_hook=unique_object)
        print(canonical(prepare_behavior(args.workload, args.workload_sha, request, args.directory)))
    else:
        print(canonical(observe_behavior(args.prepared, args.prepared_sha, args.workload, args.workload_sha,
            args.actor_directory, args.actor_request_sha, args.actor_result_sha, args.output)))
