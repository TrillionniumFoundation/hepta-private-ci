"""Execute a selected registered program and preserve independent observations.

The caller is the existing native effect owner. These JSON descriptions confer
no effect permission. The workload contains only this module's bounded, pure
software fixtures; it is not an arbitrary-code execution interface.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time
import traceback

from .model_protocol import canonical, digest, file_sha
from .software_service import REQUEST_SCHEMA, identifier, unique_object, validate_request
from .software_tasks import BUILDERS, CONTEXTS, execute


WORKLOAD_SCHEMA = "hepta.registered-software-workload.v1"
ACTION_SCHEMA = "hepta.registered-software-action.v1"


def register(output):
    """Seal fresh native-pilot fixtures before inference or outcome observation."""
    rng, episodes = random.Random(933101), []
    for index, (family, builder) in enumerate(BUILDERS.items()):
        task = builder(rng, 96+index)
        sources = task["sources"][:2]
        rng.shuffle(sources)
        candidates, private = [], {}
        for slot, source in zip(("program.left", "program.right"), sources):
            view = dict(schema="hepta.software-view.v1", context=CONTEXTS[family], specification=task["spec"], source=source)
            candidates.append(dict(candidate_id=slot, view=view))
            private[slot] = dict(task_id=digest(view), public=view, family=family, parameters=task["parameters"], inputs=task["inputs"])
        request = dict(schema=REQUEST_SCHEMA, request_id=f"registered-software/{index}", candidates=candidates)
        validate_request(request)
        episodes.append(dict(episode_id=request["request_id"], public_request=request, private_cases=private))
    value = dict(schema=WORKLOAD_SCHEMA, generator_seed=933101, slot_base=96, episodes=episodes,
        source_sha256={name: file_sha(Path(__file__).with_name(name)) for name in ("software_action.py", "software_tasks.py")},
        scope="six registered controlled program-pair tasks; membership is not a general semantic OOD detector")
    with Path(output).open("x") as stream:
        stream.write(canonical(value)+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    return dict(workload_sha256=file_sha(output), episodes=len(episodes), outcomes_observed=0)


def load_workload(path, expected_sha):
    with Path(path).open("rb") as stream:
        raw = stream.read(1024*1024+1)
    if len(raw) > 1024*1024 or hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("exact bounded workload required")
    value = json.loads(raw.decode(), object_pairs_hook=unique_object)
    if value["schema"] != WORKLOAD_SCHEMA or not 1 <= len(value["episodes"]) <= 64:
        raise ValueError("unsupported registered workload")
    for name in ("software_action.py", "software_tasks.py"):
        if value["source_sha256"][name] != file_sha(Path(__file__).with_name(name)):
            raise ValueError("workload implementation changed after registration")
    return value


def resolve_candidate(workload, request):
    fields = {"schema", "run_id", "action_id", "episode_id", "candidate_id", "public_evidence_sha256", "policy_receipt_sha256"}
    if type(request) is not dict or set(request) != fields or request["schema"] != ACTION_SCHEMA:
        raise ValueError("strict registered program action required")
    if any(not identifier(request[key]) for key in ("run_id", "action_id", "episode_id", "candidate_id")):
        raise ValueError("original native action and task identities required")
    for key in ("public_evidence_sha256", "policy_receipt_sha256"):
        value = request[key]
        if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value) or value == "0"*64:
            raise ValueError("nonzero source and already-admitted policy receipt commitments required")
    episodes = [entry for entry in workload["episodes"] if entry["episode_id"] == request["episode_id"]]
    if len(episodes) != 1 or request["candidate_id"] not in episodes[0]["private_cases"]:
        raise ValueError("program is outside the registered support")
    case = episodes[0]["private_cases"][request["candidate_id"]]
    public = [entry for entry in episodes[0]["public_request"]["candidates"] if entry["candidate_id"] == request["candidate_id"]]
    if len(public) != 1 or public[0]["view"] != case["public"] or digest(case["public"]) != case["task_id"] or case["task_id"] != request["public_evidence_sha256"]:
        raise ValueError("actual selected program differs from its predecision evidence")
    return case


def execute_action(workload_path, workload_sha, request, directory):
    workload = load_workload(workload_path, workload_sha)
    case = resolve_candidate(workload, request)
    root = Path(directory)
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    with (root/"request.json").open("x") as stream:
        stream.write(canonical(request)+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    started = time.perf_counter_ns()
    result = dict(schema="hepta.registered-software-action-result.v1", status="STARTED",
        request_sha256=digest(request), workload_sha256=workload_sha, run_id=request["run_id"],
        action_id=request["action_id"], episode_id=request["episode_id"], candidate_id=request["candidate_id"],
        public_evidence_sha256=request["public_evidence_sha256"], policy_receipt_sha256=request["policy_receipt_sha256"],
        effect_scope="actual pure program execution on independently checked private test inputs")
    try:
        outcome = execute(case)
        result.update(status="COMPLETED", verdict="FAIL" if outcome["goal_error"] else "PASS", outcome=outcome)
    except BaseException as error:
        result.update(status="UNKNOWN", verdict="NO_VERDICT", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    result.update(wall_ns=time.perf_counter_ns()-started, child_attempts=1,
                  completed_observations=int(result["status"] == "COMPLETED"))
    with (root/"result.json").open("x") as stream:
        stream.write(canonical(result)+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    generation = sub.add_parser("register")
    generation.add_argument("output")
    action = sub.add_parser("execute")
    action.add_argument("--workload", required=True)
    action.add_argument("--workload-sha", required=True)
    action.add_argument("--directory", required=True)
    args = parser.parse_args()
    if args.command == "register":
        print(canonical(register(args.output)))
    else:
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("bounded native action request required")
        request = json.loads(raw.decode(), object_pairs_hook=unique_object)
        print(canonical(execute_action(args.workload, args.workload_sha, request, args.directory)))
