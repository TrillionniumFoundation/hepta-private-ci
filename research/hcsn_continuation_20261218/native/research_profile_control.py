"""Pure command and receipt checks for the official closed Colab research profile.

This module never launches a process, changes a runtime limit, or edits runtime
configuration. The caller dispatches published commands through HeptaRuntime.
All scientific source bytes remain those already frozen for the HAR v1 seeds.
"""

import hashlib
import json
from pathlib import Path
import re

from cloud_control import freeze, relative_artifact


PROFILE_NAME = "research-3600s-128m-v1"
RUNNER_SHA256 = "e5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7"
PROFILE_SOURCE_SHA256 = "f037d5b1b2bc9faeead014a19fd00d3c69d1183ebf270b6f9677331e4e7512f1"
QUALIFICATION_SHA256 = "e87a4fa17f66fc1183bb1ddab5d5c2782de8377eceafab2b50d63fdc8aa99526"
LAUNCHER = "/home/qian-qi/.local/bin/hepta-colab-account"
TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def profile_contract():
    value = {"schema": "hepta-colab-resource-v1", "name": PROFILE_NAME,
             "limits": {"max_wall_seconds": 3600, "max_artifact_bytes": 128 << 20,
                        "max_output_bytes": 8 << 20}}
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return value | {"sha256": digest(canonical)}


def prepare(source, expected_sha256, science_source_commit, seed, payload_sha256):
    if seed not in (20261218, 20261219, 20261220):
        raise ValueError("Seed differs from the frozen training protocol")
    key = f"hcsn-har-{seed}-research-v2"
    spec = freeze(source, expected_sha256, science_source_commit, key,
                  ["har_wrapper_receipt.json", f"har_seed_{seed}_v1.tar.gz"],
                  embedded_payload_sha256=payload_sha256)
    spec.update({"schema": "hcsn.official-colab.research-profile-freeze.v2",
                 "seed": seed, "route": "official-account-manager",
                 "provision_key": key, "submission_key": key,
                 "resource_contract": profile_contract(),
                 "resource_profile_source_sha256": PROFILE_SOURCE_SHA256,
                 "runner_sha256": RUNNER_SHA256,
                 "qualification_summary_sha256": QUALIFICATION_SHA256,
                 "science_source_changed": False,
                 "actual_submitted_wall_seconds": 600,
                 "shared_science_budget_seconds": 480,
                 "archive_budget_bytes": 9 << 20,
                 "existing_runtime_or_global_configuration_modified": False,
                 "controller_recovery": "Observe original controller/provider identities; no automatic retry",
                 "previous_failure": "V1 first-seed download exceeded the legacy per-file resource contract before scientific entry"})
    return spec


def official_commands(spec, account, remote_source, output_directory, job_id=None):
    if not isinstance(account, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", account):
        raise ValueError("Use an observed configured account alias")
    source, output = Path(remote_source), Path(output_directory)
    if not source.is_absolute() or not output.is_absolute():
        raise ValueError("Stage source and outputs under absolute task-owned paths")
    base = [LAUNCHER, account]
    key = spec["provision_key"]
    scoped = [*base, "--provision-key", key]
    submit = [*scoped, "run", "submit", "--key", spec["submission_key"],
              "--code-file", str(source), "--wall-seconds", "600"]
    for name in spec["artifacts"]:
        submit.extend(["--artifact", relative_artifact(name)])
    commands = {
        "readiness": [*base, "manage", "readiness"],
        "select": [*base, "manage", "select", "--kind", "gpu", "--accelerator", "T4", "--shape", "standard"],
        "create": [*base, "manage", "create", "--key", key, "--kind", "gpu",
                   "--accelerator", "T4", "--shape", "standard", "--resource-profile", PROFILE_NAME],
        "reconcile": [*base, "manage", "reconcile", "--key", key],
        "bind": [*scoped, "manage", "bind", "--key", key],
        "inspect_key": [*scoped, "run", "inspect-key", "--key", spec["submission_key"]],
        "submit": submit,
        "release": [*base, "manage", "release", "--key", key],
    }
    if job_id is not None:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", job_id):
            raise ValueError("Use the exact observed adapter job ID")
        commands.update({"run": [*scoped, "run", "run", "--job-id", job_id],
                         "status": [*scoped, "run", "status", "--job-id", job_id],
                         "status_local": [*scoped, "run", "status", "--job-id", job_id, "--local"]})
        commands["fetch"] = {
            name: [*scoped, "run", "fetch", "--job-id", job_id, "--artifact", name,
                   "--destination", str(output / relative_artifact(name))]
            for name in spec["artifacts"]
        }
        commands["read"] = {
            name: [*scoped, "run", "read", "--job-id", job_id, "--stream", name,
                   "--offset", "0", "--limit", "65536"] for name in ("stdout", "stderr")
        }
    return commands


def validate_manager(spec, receipt, phase):
    if receipt.get("key") != spec["provision_key"]:
        raise ValueError("Manager receipt belongs to a different provisioning key")
    if receipt.get("resource_contract") != spec["resource_contract"]:
        raise ValueError("Official resource contract differs from the published closed profile")
    if receipt.get("owned_runtime") is not True or receipt.get("runtime_submit_attempts") != 1:
        raise ValueError("A single task-owned allocation has not been confirmed")
    expected = {"accelerator": "T4", "variant": "GPU", "shape": "STANDARD"}
    if receipt.get("actual_spec") != expected:
        raise ValueError("Actual accelerator differs from the frozen task request")
    if receipt.get("phase") != phase:
        raise ValueError("Manager phase has not reached the required state")
    if phase in ("bound", "released"):
        if receipt.get("bound_resource_contract_sha256") != spec["resource_contract"]["sha256"]:
            raise ValueError("Task profile is not bound to the exact resource contract")
        if receipt.get("owned_kernel") is not True or receipt.get("kernel_submit_attempts") != 1:
            raise ValueError("A single task-owned kernel was not confirmed")
    if phase == "released" and receipt.get("release_submit_attempts") != 1:
        raise ValueError("A single owned-runtime release was not confirmed")


def validate_inspection(spec, binding, inspection):
    validate_manager(spec, binding, "bound")
    if (inspection.get("idempotency_key") != spec["submission_key"]
            or inspection.get("profile_hash") != binding.get("profile_hash")
            or inspection.get("found") is not True or inspection.get("ledger_present") is not True):
        raise ValueError("Original submission key and bound profile were not observed")
    request = inspection.get("request", {})
    expected = {"code_sha256": spec["source_sha256"], "runner_sha256": RUNNER_SHA256,
                "runner_matches_current": True, "wall_seconds": 600}
    if any(request.get(key) != value for key, value in expected.items()):
        raise ValueError("Scientific source, runner, or actual wall-time intent changed")
    if sorted(request.get("artifacts", [])) != sorted(spec["artifacts"]):
        raise ValueError("Original declared artifact set changed")
    validate_job(spec, binding, inspection["job"])


def validate_job(spec, binding, job, terminal=False):
    if job.get("code_sha256") != spec["source_sha256"]:
        raise ValueError("Observed scientific source differs from frozen bytes")
    if any(job.get(key) != binding.get(key) for key in ("endpoint", "kernel_id")):
        raise ValueError("Observed job belongs to a different bound runtime")
    if type(job.get("submit_attempts")) is not int or job["submit_attempts"] not in (0, 1):
        raise ValueError("The scientific submit count is outside the single-attempt contract")
    if terminal and (job.get("state") not in TERMINAL
                     or job.get("cloud_execution_stopped") is not True
                     or job.get("submit_attempts") != 1):
        raise ValueError("Stopped single-attempt scientific execution is not confirmed")


def verify_collection(spec, binding, inspection, terminal, fetches, release, directory):
    validate_inspection(spec, binding, inspection)
    validate_job(spec, binding, terminal, terminal=True)
    validate_manager(spec, release, "released")
    job_id = inspection["job"]["job_id"]
    if terminal["job_id"] != job_id:
        raise ValueError("Terminal record differs from the inspected original job")
    if {row.get("artifact") for row in fetches} != set(spec["artifacts"]) or len(fetches) != len(spec["artifacts"]):
        raise ValueError("Collected artifact set differs from the frozen contract")
    verified, total = [], 0
    for row in fetches:
        name = relative_artifact(row["artifact"])
        expected = terminal.get("artifacts", {}).get(name, {})
        if (row.get("job_id") != job_id or row.get("verified") is not True
                or row.get("size") != expected.get("size") or row.get("sha256") != expected.get("sha256")):
            raise ValueError("Official fetched bytes differ from the terminal manifest")
        data = (Path(directory) / name).read_bytes()
        if len(data) != row["size"] or digest(data) != row["sha256"]:
            raise ValueError("Copied artifact differs from its official fetch receipt")
        total += len(data)
        verified.append({"name": name, "bytes": len(data), "sha256": digest(data)})
    verified_logs = []
    for name in ("stdout", "stderr"):
        expected = terminal.get("artifacts", {}).get(name, {})
        data = (Path(directory) / (name + ".log")).read_bytes()
        if len(data) != expected.get("size") or digest(data) != expected.get("sha256"):
            raise ValueError("Copied log differs from its terminal manifest identity")
        total += len(data)
        verified_logs.append({"name": name, "bytes": len(data), "sha256": digest(data)})
    if total > spec["collection_bytes"]:
        raise ValueError("Actual artifacts and logs exceed the retained 10-MiB cap")
    return {"schema": "hcsn.official-adapter.verified-collection.v2",
            "verification_passed": True, "request_id": spec["request_id"],
            "route": spec["route"], "resource_contract": spec["resource_contract"],
            "actual_submitted_wall_seconds": 600, "shared_science_budget_seconds": 480,
            "source_sha256": spec["source_sha256"], "source_commit": spec["source_commit"],
            "embedded_scientific_payload_sha256": spec["embedded_scientific_payload_sha256"],
            "scientific_state": terminal["state"], "scientific_submission_count": 1,
            "cloud_execution_stopped": True, "owned_runtime_released": True,
            "release_submit_attempts": 1, "artifacts": verified, "logs": verified_logs,
            "provider_run_payload_sha256": terminal["payload_sha256"],
            "scientific_validation": "Separate validation of original task outputs is required",
            "account_identity_and_runtime_identifiers_omitted": True}
