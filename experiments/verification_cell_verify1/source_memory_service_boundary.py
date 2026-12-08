"""New cold-process validation on already exposed public probes, no new labels."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from .model_protocol import canonical, digest, file_sha
from .source_memory_cold import load_checkpoint, probes
from .source_memory_service import _write


def run(checkpoint, checkpoint_sha, cold_request, output):
    from .source_memory_service_artifact import source_manifest
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    source = root/"source/experiments/verification_cell_verify1"
    source.mkdir(parents=True)
    (source.parent/"__init__.py").write_text("")
    manifest = source_manifest()
    for name, expected in manifest.items():
        original = Path(__file__).parent/name
        destination = source/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, destination)
        if file_sha(destination) != expected:
            raise ValueError("private source copy changed")
    if source_manifest(source) != manifest:
        raise ValueError("private recursive source roster differs")
    _write(root/"SOURCE.json", manifest)
    shutil.copyfile(checkpoint, root/"CHECKPOINT.json")
    saved, _ = load_checkpoint(root/"CHECKPOINT.json", checkpoint_sha)
    requests = []
    for name, pair in probes(saved, json.loads(Path(cold_request).read_text()), "alpha").items():
        requests.append(dict(schema="hepta.software-inference-request.v1", request_id=name,
            candidates=[dict(candidate_id=f"candidate-{i}", view=item["public"])
                        for i, item in enumerate(pair)]))
    _write(root/"PLAN.json", dict(schema="hepta.source-memory-cold-boundary.recovery-v2",
        source_sha256=manifest, checkpoint_sha256=checkpoint_sha, public_requests=requests,
        repeats=2, new_scientific_samples=0, actual_program_executions=0,
        scope="new domain-bound service; old exposed development and original TRAIN probes",
        expected_new_model_forwards=0, expected_new_training=0))
    bootstrap = "import sys,runpy;sys.path.insert(0,sys.argv[1]);module=sys.argv[2];sys.argv=[module]+sys.argv[3:];runpy.run_module(module,run_name='__main__')"
    began = time.perf_counter_ns()
    records, processes = [], []
    for request in requests:
        for repeat in range(2):
            ordinal = len(processes)
            directory = root/f"service-{ordinal}"
            command = [sys.executable, "-I", "-B", "-c", bootstrap, str(root/"source"),
                "experiments.verification_cell_verify1.source_memory_service",
                "--checkpoint", str(root/"CHECKPOINT.json"), "--checkpoint-sha", checkpoint_sha,
                "--directory", str(directory)]
            call = dict(ordinal=ordinal, request_sha256=digest(request),
                        started_unix_ns=time.time_ns(), command=command)
            _write(root/f"PROCESS-{ordinal}-ATTEMPT.json", call)
            started = time.perf_counter_ns()
            try:
                process = subprocess.run(command, input=canonical(request), text=True,
                                         capture_output=True, timeout=20)
                call.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
            except BaseException as error:
                call.update(error=dict(type=type(error).__name__, message=str(error)),
                            returncode=None, completed_memory_queries=None)
                raise
            finally:
                call.update(wall_ns=time.perf_counter_ns()-started, finished_unix_ns=time.time_ns())
                processes.append(call)
                _write(root/f"PROCESS-{ordinal}.json", call)
            if process.returncode != 0:
                raise RuntimeError("cold service failed; preserve original process and partial artifacts")
            result = json.loads(process.stdout)
            if (result["status"] != "COMPLETED" or result["inference_cost"]["count_memory_returns"] != 4
                    or result["inference_cost"]["actual_model_forwards"] != 0
                    or result["inference_cost"]["actual_program_executions"] != 0):
                raise ValueError("actual cold inference contract differs")
            plan = json.loads((directory/"PLAN.json").read_text())
            records.append(dict(probe=request["request_id"], repeat=repeat, pid=plan["pid"],
                policy_artifact_sha256=result["artifact_sha256"],
                domain_sidecar_sha256=result["domain_sidecar_sha256"],
                parameter_state_sha256=result["parameter_state_sha256"],
                predictions=result["predictions"], evaluation_policies=result["evaluation_policies"],
                inference_cost=result["inference_cost"], plan_sha256=file_sha(directory/"PLAN.json")))
    for left, right in zip(records[::2], records[1::2]):
        for field in ("policy_artifact_sha256", "domain_sidecar_sha256",
                      "parameter_state_sha256", "predictions", "evaluation_policies"):
            if left[field] != right[field]:
                raise ValueError("independent cold processes disagree")
    if len({row["pid"] for row in records}) != len(records):
        raise ValueError("cold process identities were reused")
    result = dict(schema="hepta.source-memory-cold-boundary-result.recovery-v2",
        status="BOUNDARY_PASS", source_sha256=file_sha(root/"SOURCE.json"),
        checkpoint_sha256=checkpoint_sha, records=records, cold_entry_processes=len(processes),
        actual_count_memory_queries=sum(r["inference_cost"]["count_memory_returns"] for r in records),
        unique_original_training_programs=60, new_scientific_samples=0,
        actual_program_executions=0, actual_model_forwards=0, actual_new_training=0,
        wall_ns=time.perf_counter_ns()-began, timing_boundary="before_terminal_RESULT_write",
        native_qualification=False, effect_authority=False, adoption_status="NO_ADOPTION")
    _write(root/"RESULT.json", result)
    return {key: result[key] for key in ("status", "cold_entry_processes",
            "actual_count_memory_queries", "wall_ns", "new_scientific_samples")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("checkpoint", "checkpoint-sha", "cold-request", "output"):
        parser.add_argument("--"+field, required=True)
    args = parser.parse_args()
    print(canonical(run(args.checkpoint, args.checkpoint_sha, args.cold_request, args.output)))
