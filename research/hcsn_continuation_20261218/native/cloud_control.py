"""Pure helpers for frozen official Colab requests and collected evidence.

This module neither launches commands nor retries processes. The caller uses
the configured HeptaRuntime process tools with the returned explicit argv.
"""

import hashlib
from pathlib import Path, PurePosixPath
import re


SOURCE_LIMIT_BYTES = 262144
ARTIFACT_LIMIT = 32
ALLOCATION_LIMIT_SECONDS = 600
DEFAULT_COLLECTION_BYTES = 10485760
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")


def relative_artifact(name):
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("Artifact name must be a relative POSIX path")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError("Artifact path must remain inside the task work directory")
    return name


def freeze(source, expected_sha256, source_commit, request_id, artifacts,
           source_budget_seconds=480, allocation_seconds=600,
           collection_bytes=DEFAULT_COLLECTION_BYTES, embedded_payload_sha256=None):
    """Bind exact source bytes and publisher-supplied provenance before dispatch."""
    source = Path(source)
    if not SHA256.fullmatch(expected_sha256):
        raise ValueError("A full frozen source SHA256 is required")
    if not COMMIT.fullmatch(source_commit):
        raise ValueError("A full publisher-verified Git commit is required")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", request_id):
        raise ValueError("Use a bounded lowercase task-specific request identity")
    if not 0 < source.stat().st_size <= SOURCE_LIMIT_BYTES:
        raise ValueError("The source exceeds the verified single-file payload contract")
    content = source.read_bytes()
    observed_hash = hashlib.sha256(content).hexdigest()
    if observed_hash != expected_sha256:
        raise ValueError("Source bytes differ from the frozen SHA256")
    names = [relative_artifact(name) for name in artifacts]
    if not names or len(names) > ARTIFACT_LIMIT or len(names) != len(set(names)):
        raise ValueError("Artifact names must be nonempty, unique, and at most 32")
    if not 0 < source_budget_seconds < allocation_seconds <= ALLOCATION_LIMIT_SECONDS:
        raise ValueError("Keep the source budget below the current 600-second allocation cap")
    if not isinstance(collection_bytes, int) or not 0 < collection_bytes <= DEFAULT_COLLECTION_BYTES:
        raise ValueError("This helper is qualified only for collection budgets up to 10 MiB")
    if embedded_payload_sha256 is not None and not SHA256.fullmatch(embedded_payload_sha256):
        raise ValueError("Embedded scientific payload identity must be a full SHA256")
    return {
        "schema": "hcsn.official-cloud.freeze.v1",
        "request_id": request_id, "provider": "colab", "accelerator": "T4",
        "source_file": source.name, "source_bytes": len(content),
        "source_sha256": observed_hash, "source_commit": source_commit,
        "embedded_scientific_payload_sha256": embedded_payload_sha256,
        "artifacts": names, "source_budget_seconds": source_budget_seconds,
        "allocation_seconds": allocation_seconds, "collection_bytes": collection_bytes,
        "automatic_scientific_retry": False,
    }


def official_commands(spec, launcher, remote_source):
    """Build explicit official CLI arguments; do not execute or select an account."""
    if not PurePosixPath(launcher).is_absolute() or not PurePosixPath(remote_source).is_absolute():
        raise ValueError("The configured launcher and staged source need absolute paths")
    request = ["--request-id", spec["request_id"]]
    plan = [launcher, "plan", "--provider", spec["provider"], "--accelerator",
            spec["accelerator"], "--timeout", str(spec["allocation_seconds"]),
            "--json", *request, "--source", remote_source]
    for name in spec["artifacts"]:
        plan.extend(["--artifact", relative_artifact(name)])
    return {
        "plan": plan,
        "execute": [launcher, "execute", *request],
        "inspect": [launcher, "inspect", *request],
        "collect": [launcher, "collect", *request, "--max-bytes", str(spec["collection_bytes"])],
    }


def validate_request_identity(spec, record):
    """Check the official request and any observed scientific source identity."""
    intent = record.get("intent", {})
    expected = {
        "accelerator": spec["accelerator"], "requested_provider": spec["provider"],
        "source_sha256": spec["source_sha256"], "timeout": spec["allocation_seconds"],
    }
    if record.get("request_id") != spec["request_id"] or record.get("provider") != spec["provider"]:
        raise ValueError("Router request identity or provider mismatch")
    if any(intent.get(key) != value for key, value in expected.items()):
        raise ValueError("Frozen scientific intent differs from the router record")
    if sorted(intent.get("artifacts", [])) != sorted(spec["artifacts"]):
        raise ValueError("Artifact identity differs from the frozen request")
    for phase in ["submit_local", "run", "observation"]:
        receipt = record.get("receipts", {}).get(phase, {})
        if receipt.get("code_sha256") not in (None, spec["source_sha256"]):
            raise ValueError("Observed cloud source differs from the frozen source")
        if receipt.get("submit_attempts", 0) > 1:
            raise ValueError("Scientific submission count exceeds the qualified single attempt")


def concise_lifecycle(spec, record):
    """Whitelist scientific identities and lifecycle evidence, excluding account state."""
    validate_request_identity(spec, record)
    receipts = record.get("receipts", {})
    run = receipts.get("observation") or receipts.get("run") or {}
    release = receipts.get("release", {})
    outputs = record.get("outputs", {})
    manifest = record.get("artifact_manifest", {})
    return {
        "schema": "hcsn.official-cloud.lifecycle.v1",
        "request_id": record["request_id"], "provider": record["provider"],
        "router_version": record.get("router_version"), "state": record.get("state"),
        "created_at": record.get("created_at"), "updated_at": record.get("updated_at"),
        "source_sha256": spec["source_sha256"], "source_commit": spec.get("source_commit"),
        "source_bytes": spec.get("source_bytes"),
        "embedded_scientific_payload_sha256": spec.get("embedded_scientific_payload_sha256"),
        "allocation_seconds": spec["allocation_seconds"],
        "source_budget_seconds": spec.get("source_budget_seconds"),
        "outcome": {key: record.get("outcome", {}).get(key) for key in [
            "compute_succeeded", "provider_terminal_state", "accelerator_requested",
            "accelerator_execution_verification",
        ]},
        "cloud_process": {key: run.get(key) for key in [
            "state", "cloud_execution_stopped", "code_sha256", "submit_attempts", "error_code",
        ]},
        "provider_execution_payload_sha256": run.get("payload_sha256"),
        "actual_spec": release.get("actual_spec", receipts.get("allocate", {}).get("actual_spec")),
        "release": {key: release.get(key) for key in [
            "phase", "owned_runtime", "owned_kernel", "runtime_submit_attempts",
            "kernel_submit_attempts", "release_submit_attempts", "updated_at",
        ]},
        "effects": {name: {key: item.get(key) for key in ["status", "at"]}
                    for name, item in record.get("effects", {}).items()},
        "artifact_manifest": {
            name: {key: item.get(key) for key in ["sha256", "size"]}
            for name, item in manifest.items()
        },
        "downloaded_artifacts": [
            {key: item.get(key) for key in ["name", "bytes", "sha256"]}
            for item in outputs.get("files", [])
        ],
        "missing_expected_artifacts": outputs.get("missing_expected_artifacts"),
        "logs": {
            name: {key: item.get(key) for key in ["bytes", "sha256", "complete"]}
            for name, item in outputs.get("logs", {}).items()
        },
        "account_aliases_identity_hashes_endpoints_and_kernel_ids_omitted": True,
        "scientific_qualification": "Requires separate task-specific raw artifact validation",
    }


def verify_collection(spec, record, artifact_directory):
    """Verify terminal collection, task-owned release, and copied scientific bytes."""
    summary = concise_lifecycle(spec, record)
    if summary["state"] != "COLLECTED":
        raise ValueError("The official router has not confirmed collection")
    run, release = summary["cloud_process"], summary["release"]
    if run["cloud_execution_stopped"] is not True or run["submit_attempts"] != 1:
        raise ValueError("A stopped, single-submission scientific process was not confirmed")
    if release["phase"] != "released" or release["owned_runtime"] is not True:
        raise ValueError("Release of this request's owned runtime was not confirmed")
    if summary["missing_expected_artifacts"] != []:
        raise ValueError("The official collection reports missing scientific artifacts")
    downloaded = summary["downloaded_artifacts"]
    if len(downloaded) != len(spec["artifacts"]) or {item["name"] for item in downloaded} != set(spec["artifacts"]):
        raise ValueError("The collected artifact set differs from the frozen request")
    verified = []
    for item in downloaded:
        name = relative_artifact(item["name"])
        expected = summary["artifact_manifest"].get(name)
        if expected != {"size": item["bytes"], "sha256": item["sha256"]}:
            raise ValueError("Collected artifact metadata differs from the remote manifest")
        path = Path(artifact_directory) / name
        if path.stat().st_size != item["bytes"]:
            raise ValueError("Copied artifact size differs from the collected identity")
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(65536), b""):
                digest.update(chunk)
        if digest.hexdigest() != item["sha256"]:
            raise ValueError("Copied artifact hash differs from the collected identity")
        verified.append(dict(item))
    summary["locally_verified_artifacts"] = verified
    summary["collection_identity_verified"] = True
    return summary
