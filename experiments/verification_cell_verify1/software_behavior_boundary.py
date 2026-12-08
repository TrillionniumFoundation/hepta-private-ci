"""Three real processes around each exposed development-fixture action.

Constant policy artifacts and owner labels are explicitly boundary-only. This
does not create native signatures, independent folds, or future-window credit.
"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from .model_protocol import canonical, digest, file_sha
from .software_action import ACTION_SCHEMA, register
from .software_behavior import REQUEST_SCHEMA, write_once


def run(output):
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    source = root/"source/experiments/verification_cell_verify1"
    source.mkdir(parents=True)
    (root/"source/experiments/__init__.py").write_text("")
    for path in Path(__file__).parent.glob("*.py"):
        shutil.copyfile(path, source/path.name)
    write_once(root/"SOURCE.json", {path.name: file_sha(path) for path in sorted(source.glob("*.py"))})
    workload_path = root/"WORKLOAD.json"
    register(workload_path)
    workload_sha = file_sha(workload_path)
    workload = json.loads(workload_path.read_text())
    policy_artifacts = {}
    for role, probabilities in (("baseline", [1.0, 0.0]), ("candidate", [0.0, 1.0])):
        policy_artifacts[role] = write_once(root/(role+"-POLICY.json"), dict(
            kind="constant_action_distribution_boundary_only", probabilities=probabilities,
            source_sha256=file_sha(__file__), native_authority=False))
    bootstrap = "import sys,runpy;sys.path.insert(0,sys.argv[1]);module=sys.argv[2];sys.argv=[module]+sys.argv[3:];runpy.run_module(module,run_name='__main__')"
    calls, rows = [], []
    began = time.perf_counter_ns()
    def invoke(module, arguments, input_value=None):
        started = time.time_ns()
        command = [sys.executable, "-I", "-B", "-c", bootstrap, str(root/"source"),
                   "experiments.verification_cell_verify1."+module]+arguments
        process = subprocess.run(command, input=canonical(input_value) if input_value is not None else None,
            capture_output=True, text=True, timeout=30)
        call = dict(module=module, arguments=arguments, started_unix_ns=started, finished_unix_ns=time.time_ns(),
            returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
        calls.append(call)
        write_once(root/("PROCESS-"+str(len(calls))+".json"), call)
        if process.returncode:
            raise RuntimeError("original boundary subprocess failed; partial source and calls retained")
        return json.loads(process.stdout), call
    for index, episode in enumerate(workload["episodes"]):
        public = episode["public_request"]
        directory, actor = root/("prepare-"+str(index)), root/("actor-"+str(index))
        policies = {role: dict(policy_id="boundary-only/"+role, source_sha256=file_sha(__file__),
            artifact_sha256=policy_artifacts[role], public_request_sha256=digest(public),
            candidate_ids=[item["candidate_id"] for item in public["candidates"]], action_probabilities=probabilities)
            for role, probabilities in (("baseline", [1.0, 0.0]), ("candidate", [0.0, 1.0]))}
        request = dict(schema=REQUEST_SCHEMA, run_id="boundary-only/run", action_id="boundary-only/action/"+str(index),
            workload_episode_id=episode["episode_id"], policies=policies,
            owner_context={name: "boundary-only/unqualified/"+name for name in
                           ("principal_id", "fold_id", "window_id", "episode_id", "objective_id")})
        preparation, prepare_call = invoke("software_behavior", ["prepare", "--workload", str(workload_path),
            "--workload-sha", workload_sha, "--directory", str(directory)], request)
        action = dict(schema=ACTION_SCHEMA, run_id=request["run_id"], action_id=request["action_id"],
            episode_id=episode["episode_id"], candidate_id=preparation["chosen_candidate_id"],
            public_evidence_sha256=preparation["chosen_public_sha256"],
            policy_receipt_sha256=digest(dict(scope="boundary_only_no_native_authority", preparation=preparation)))
        result, actor_call = invoke("software_action", ["execute", "--workload", str(workload_path),
            "--workload-sha", workload_sha, "--directory", str(actor)], action)
        observed, observer_call = invoke("software_behavior", ["observe", "--prepared", str(directory/"PREPARED.json"),
            "--prepared-sha", preparation["prepared_sha256"], "--workload", str(workload_path), "--workload-sha", workload_sha,
            "--actor-directory", str(actor), "--actor-request-sha", file_sha(actor/"request.json"),
            "--actor-result-sha", file_sha(actor/"result.json"), "--output", str(root/("OBSERVED-"+str(index)+".json"))])
        prepared = json.loads((directory/"PREPARED.json").read_text())
        if (observed["status"] != "OBSERVED_CHOSEN_ONLY" or observed["targets"].count(None) != 1
                or not prepared["prepared_unix_ns"] < prepare_call["finished_unix_ns"]
                <= actor_call["started_unix_ns"] < actor_call["finished_unix_ns"] <= observer_call["started_unix_ns"]
                or {row["outcome_operation_id"] for row in observed["ope_rows"]} != {result["outcome"]["operation_id"]}):
            raise ValueError("real prospective phase timing or common observed outcome differs")
        rows.append(dict(workload_episode_id=episode["episode_id"], chosen_index=prepared["chosen_index"],
            prepared_sha256=preparation["prepared_sha256"], observation_sha256=observed["observation_sha256"],
            targets=observed["targets"], ope_rows=observed["ope_rows"], actual_program_attempts=1,
            prepared_unix_ns=prepared["prepared_unix_ns"], actor_started_unix_ns=actor_call["started_unix_ns"]))
    result = dict(schema="hepta.prospective-behavior-process-boundary.v1", status="BOUNDARY_PASS", episodes=rows,
        actual_program_attempts=len(rows), cold_entry_processes=len(calls), neural_forwards=0,
        wall_ns=time.perf_counter_ns()-began, new_scientific_samples=0, native_signatures_created=0,
        native_folds_or_future_windows_certified=False, policy_provenance="actual constant boundary artifacts only",
        adopted=False, authority=False, source_sha256=file_sha(root/"SOURCE.json"))
    write_once(root/"RESULT.json", result)
    return {key: result[key] for key in ("status", "actual_program_attempts", "cold_entry_processes", "wall_ns", "new_scientific_samples")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    print(canonical(run(parser.parse_args().output)))
