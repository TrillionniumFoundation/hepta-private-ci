"""Verify collected Colab bytes and their original source binding without computation."""
import ast
import hashlib
import json
from pathlib import Path


def verify(directory):
    directory = Path(directory)
    receipt = json.loads((directory / "COLAB_EXECUTION_PUBLIC.json").read_text())
    job = receipt["final_router_record"]
    checks = []

    def require(name, condition):
        checks.append({"check": name, "passed": bool(condition)})
        if not condition:
            raise ValueError(name)

    require("original_request", job["request_id"] == "hcsn-rollover-oracle-014ef8a0171a-cpu-v1")
    require("collected", job["state"] == "COLLECTED")
    require("compute_succeeded", job["outcome"]["compute_succeeded"] is True)
    require("provider_succeeded", job["outcome"]["provider_terminal_state"] == "succeeded")
    require("cpu_requested", job["intent"]["accelerator"] == "cpu")
    require("cpu_allocated", job["receipts"]["allocate"]["actual_spec"]["accelerator"] == "NONE")
    require("single_allocation", job["receipts"]["allocate"]["runtime_submit_attempts"] == 1)
    require("single_submission", job["receipts"]["observation"]["submit_attempts"] == 1)
    require("cloud_terminal", job["receipts"]["observation"]["cloud_execution_stopped"] is True)
    require("owned_runtime_released", job["receipts"]["release"]["owned_runtime"] is True
            and job["receipts"]["release"]["phase"] == "released"
            and job["receipts"]["release"]["release_submit_attempts"] == 1)
    require("no_missing_artifacts", job["outputs"]["missing_expected_artifacts"] == [])

    for stage in receipt["stage_terminals"]:
        terminal = stage["outer_terminal"]
        require(stage["stage"] + "_complete_outer_process",
                terminal["state"] == "succeeded" and terminal["exit_code"] == 0
                and terminal["output_complete"] is True
                and terminal["output_durable"] is True
                and not terminal["timed_out"])
    states = {stage["stage"]: stage["router_state"] for stage in receipt["stage_terminals"]}
    require("intermediate_unknowns_preserved", states["execute"] == "RECONCILIATION_REQUIRED"
            and states["inspect"] == "RECONCILIATION_REQUIRED")
    inspection = next(s for s in receipt["stage_terminals"] if s["stage"] == "inspect")
    require("original_read_timeout_preserved", inspection["provider_observation"]["error_code"] == "ReadTimeout")
    require("original_run_error_preserved", job["receipts"]["run"]["error_code"] == "FileNotFoundError")
    require("release_after_retention",
            [e["event"] for e in job["events"]].index("artifacts_verified_and_retained")
            < [e["event"] for e in job["events"]].index("complete_and_resources_reconciled"))

    names = {"result.json": "RESULTS.colab.json", "stdout": "COLAB.stdout.json",
             "stderr": "COLAB.stderr.txt"}
    retained = []
    for manifest_name, local_name in names.items():
        data = (directory / local_name).read_bytes()
        expected = job["artifact_manifest"][manifest_name]
        digest = hashlib.sha256(data).hexdigest()
        require(local_name + "_bytes", len(data) == expected["size"])
        require(local_name + "_sha256", digest == expected["sha256"])
        retained.append({"filename": local_name, "bytes": len(data), "sha256": digest})

    result = json.loads((directory / "RESULTS.colab.json").read_text())
    stdout = json.loads((directory / "COLAB.stdout.json").read_text())
    require("stdout_matches_result", stdout == result)
    require("numerical_checks_passed", result["passed"] is True and all(result["checks"].values()))
    require("all_sampled_profiles_accounted",
            result["sampled_profiles"] == result["accepted_profiles"] + len(result["rejected_profiles"]))
    source = (directory / "rollover_colab_job.py").read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    require("wrapper_source_binding", digest == result["job_source_sha256"]
            == job["intent"]["source_sha256"] == job["receipts"]["observation"]["code_sha256"])

    bindings = {}
    for statement in ast.parse(source).body:
        if (isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name)
                and statement.targets[0].id in {"SOURCES", "EXPECTED_SHA256"}):
            bindings[statement.targets[0].id] = ast.literal_eval(statement.value)
    require("embedded_source_set", set(bindings["SOURCES"]) == set(result["pinned_source_sha256"]))
    repo = directory.resolve().parents[2]
    paths = {"oracle.py": "tools/hcsn/rollover_oracle_20261228/oracle.py",
             "qualify.py": "tools/hcsn/rollover_oracle_20261228/qualify.py",
             "kernel.py": "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"}
    for name, text in bindings["SOURCES"].items():
        content = text.encode()
        digest = hashlib.sha256(content).hexdigest()
        require(name + "_source_sha256", digest == bindings["EXPECTED_SHA256"][name]
                == result["pinned_source_sha256"][name])
        require(name + "_current_source_unchanged", (repo / paths[name]).read_bytes() == content)
    return {"schema": "hepta.hcsn.colab-collection-verification.v1", "passed": True,
            "request_id": job["request_id"], "checks": checks, "retained": retained,
            "model_or_numerical_reexecution": False,
            "scope": "Saved bytes, source binding and retained runtime receipts; not independent remote attestation."}


if __name__ == "__main__":
    print(json.dumps(verify(Path(__file__).resolve().parent), indent=2, allow_nan=False))

