#!/usr/bin/env python3
"""Verify an externally produced runtime.codex target-host receipt.

The real-effect harness is intentionally outside the repository-controlled
process. This verifier consumes its evidence, verifies an Ed25519 signature via
OpenSSL, enforces the closed-world claim boundary and checks every retained
artifact digest. It never creates a production receipt itself.
"""

import argparse
import math
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

if __package__:
    from .runtime_codex_evidence import (
        EvidenceError,
        MAX_EVIDENCE_BYTES,
        MAX_JSON_BYTES,
        bounded_text,
        canonical,
        digest,
        exact_object,
        hex_digest,
        integer,
        load_json,
        read_beneath,
        relative_path,
        verify_entry,
    )
else:
    from runtime_codex_evidence import (
        EvidenceError,
        MAX_EVIDENCE_BYTES,
        MAX_JSON_BYTES,
        bounded_text,
        canonical,
        digest,
        exact_object,
        hex_digest,
        integer,
        load_json,
        read_beneath,
        relative_path,
        verify_entry,
    )

SCHEMA = "hepta.runtime-codex.target-host-qualification.v2"
REQUEST_SCHEMA = "hepta.runtime-codex.target-host-request.v1"
POLICY_SCHEMA = "hepta.runtime-codex.target-host-policy.v1"
MAX_REQUEST_AGE_MS = 3 * 60 * 60 * 1000
CLOCK_SKEW_MS = 30_000
ReceiptError = EvidenceError
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX128 = re.compile(r"^[0-9a-f]{128}$")
REQUIRED_FAULTS = {
    "provider_ack_loss",
    "provider_event_lag",
    "app_server_process_loss",
    "agentd_process_loss",
    "worker_process_loss",
    "restart_reconciliation",
    "duplicate_owner",
    "stale_revision",
    "authority_revocation_race",
    "authority_rollback",
    "socket_replacement",
    "disk_full",
    "journal_fsync_failure",
}
REQUIRED_LATENCIES = {
    "authority_claim_ms",
    "durable_prepare_ms",
    "turn_start_ack_ms",
    "first_token_ms",
    "last_token_ms",
    "terminal_event_ms",
    "reconciliation_ms",
}


def full_sha(value: Any, field: str) -> str:
    return hex_digest(value, field, 40)


def sha256(value: Any, field: str) -> str:
    return hex_digest(value, field)


def positive(value: Any, field: str) -> int:
    return integer(value, field)


def canonical_payload(receipt: dict[str, Any]) -> bytes:
    unsigned = dict(receipt)
    unsigned.pop("signature", None)
    return canonical(unsigned)


def verify_signature(
    receipt: dict[str, Any], public_key: Path, expected_key_digest: str
) -> None:
    signature = receipt.get("signature")
    if not isinstance(signature, dict) or set(signature) != {"algorithm", "value"}:
        raise ReceiptError("signature must contain exactly algorithm and value")
    if signature.get("algorithm") != "ed25519":
        raise ReceiptError("only Ed25519 target-host receipts are accepted")
    value = signature.get("value")
    if not isinstance(value, str) or not HEX128.fullmatch(value):
        raise ReceiptError("invalid Ed25519 signature encoding")
    key_bytes = read_beneath(public_key.absolute().parent, public_key.name, 65536)
    parsed = subprocess.run(
        ["openssl", "pkey", "-pubin", "-outform", "DER"],
        input=key_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=10,
        check=True,
    ).stdout
    # SubjectPublicKeyInfo with the Ed25519 OID and exactly one 32-byte key.
    if len(parsed) != 44 or parsed[:12].hex() != "302a300506032b6570032100":
        raise ReceiptError("receipt verification key is not Ed25519")
    if digest(parsed) != sha256(expected_key_digest, "expected receipt key"):
        raise ReceiptError("receipt verification key differs from external policy")
    with tempfile.TemporaryDirectory(prefix="runtime-codex-receipt-") as directory:
        root = Path(directory)
        key_path = root / "key.der"
        key_path.write_bytes(parsed)
        payload_path = root / "payload.bin"
        signature_path = root / "signature.bin"
        payload_path.write_bytes(canonical_payload(receipt))
        signature_path.write_bytes(bytes.fromhex(value))
        completed = subprocess.run(
            (
                "openssl",
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(key_path),
                "-keyform",
                "DER",
                "-rawin",
                "-in",
                str(payload_path),
                "-sigfile",
                str(signature_path),
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=10,
        )
        if completed.returncode != 0:
            raise ReceiptError(
                "target-host receipt signature verification failed: "
                + completed.stderr.decode(errors="replace").strip()
            )


def verify_evidence(receipt: dict[str, Any], evidence_root: Path) -> set[str]:
    entries = receipt.get("evidence")
    if not isinstance(entries, list) or not (1 <= len(entries) <= 256):
        raise ReceiptError("evidence inventory must contain 1..256 entries")
    seen = set()
    digests = set()
    total = 0
    for entry in entries:
        entry = exact_object(entry, {"path", "bytes", "sha256"}, "evidence entry")
        relative_path(entry["path"])
        if entry["path"] in seen:
            raise ReceiptError("duplicate retained evidence path")
        seen.add(entry["path"])
        positive(entry["bytes"], "evidence bytes")
        total += entry["bytes"]
        if total > MAX_EVIDENCE_BYTES:
            raise ReceiptError("total retained evidence exceeds its byte bound")
        verify_entry(evidence_root, entry)
        digests.add(entry["sha256"])
    return digests


def verify_request(path: Path, expected_digest: str) -> dict:
    raw = read_beneath(path.absolute().parent, path.name, MAX_JSON_BYTES)
    if digest(raw) != sha256(expected_digest, "expected request digest"):
        raise ReceiptError("qualification request changed after run admission")
    # The hash binds the exact retained bytes; the parser rejects duplicate keys.
    if __package__:
        from .runtime_codex_evidence import json_bytes
    else:
        from runtime_codex_evidence import json_bytes
    request = exact_object(
        json_bytes(raw),
        {
            "schema",
            "sourceSha",
            "sourceTree",
            "harnessSha256",
            "canaryOperationPrefix",
            "nonceSha256",
            "requestedAtUnixMs",
            "workflowRun",
        },
        "target-host request",
    )
    if request["schema"] != REQUEST_SCHEMA:
        raise ReceiptError("unsupported qualification request")
    full_sha(request["sourceSha"], "request source")
    full_sha(request["sourceTree"], "request tree")
    sha256(request["harnessSha256"], "request harness")
    sha256(request["nonceSha256"], "request nonce")
    positive(request["requestedAtUnixMs"], "request start")
    prefix = bounded_text(request["canaryOperationPrefix"], "canary prefix", 96)
    if re.fullmatch(r"[A-Za-z0-9._:-]+", prefix) is None:
        raise ReceiptError("invalid canary operation prefix")
    run = exact_object(
        request["workflowRun"],
        {"repository", "runId", "runAttempt", "job", "workflowSha"},
        "workflow run",
    )
    for name, value in run.items():
        bounded_text(value, f"workflowRun.{name}")
    full_sha(run["workflowSha"], "trusted workflow implementation")
    if any(
        re.fullmatch(r"[1-9][0-9]*", run[name]) is None
        for name in ("runId", "runAttempt")
    ):
        raise ReceiptError("invalid workflow run identity")
    return request


def verify_percentiles(value: Any, field: str) -> None:
    if not isinstance(value, dict) or set(value) != {"p50", "p95", "p99"}:
        raise ReceiptError(f"{field} must contain exactly p50/p95/p99")
    samples = []
    for name in ("p50", "p95", "p99"):
        point = value[name]
        if type(point) not in (int, float) or not math.isfinite(point) or point < 0:
            raise ReceiptError(f"{field}.{name} is invalid")
        samples.append(float(point))
    if samples != sorted(samples):
        raise ReceiptError(f"{field} percentiles are not monotonic")


def validate_identities(value: dict) -> None:
    host = exact_object(
        value["host"],
        {
            "architecture",
            "kernelRelease",
            "machineIdSha256",
            "bootIdSha256",
            "imageSha256",
        },
        "host identity",
    )
    bounded_text(host.get("architecture"), "host.architecture", 64)
    bounded_text(host.get("kernelRelease"), "host.kernelRelease", 256)
    sha256(host.get("machineIdSha256"), "host.machineIdSha256")
    sha256(host.get("bootIdSha256"), "host.bootIdSha256")
    sha256(host.get("imageSha256"), "host.imageSha256")

    agent = exact_object(
        value["agent"],
        {
            "agentId",
            "generation",
            "binarySha256",
            "controlSocketIdentitySha256",
            "appServerSocketIdentitySha256",
            "processId",
            "processStartTicks",
        },
        "Agentd identity",
    )
    bounded_text(agent.get("agentId"), "agent.agentId", 128)
    positive(agent.get("generation"), "agent.generation")
    sha256(agent.get("binarySha256"), "agent.binarySha256")
    sha256(
        agent.get("controlSocketIdentitySha256"), "agent.controlSocketIdentitySha256"
    )
    sha256(
        agent.get("appServerSocketIdentitySha256"),
        "agent.appServerSocketIdentitySha256",
    )
    positive(agent.get("processId"), "agent.processId")
    positive(agent.get("processStartTicks"), "agent.processStartTicks")

    issuer = exact_object(
        value["issuer"],
        {
            "signerId",
            "verifyingKeySha256",
            "authorityEpoch",
            "revocationRevision",
            "socketIdentitySha256",
            "peerExecutableSha256",
            "peerCgroupSha256",
            "peerPid",
            "peerStartTicks",
        },
        "issuer identity",
    )
    bounded_text(issuer.get("signerId"), "issuer.signerId", 128)
    sha256(issuer.get("verifyingKeySha256"), "issuer.verifyingKeySha256")
    positive(issuer.get("authorityEpoch"), "issuer.authorityEpoch")
    positive(issuer.get("revocationRevision"), "issuer.revocationRevision")
    sha256(issuer.get("socketIdentitySha256"), "issuer.socketIdentitySha256")
    sha256(issuer.get("peerExecutableSha256"), "issuer.peerExecutableSha256")
    sha256(issuer.get("peerCgroupSha256"), "issuer.peerCgroupSha256")
    positive(issuer.get("peerPid"), "issuer.peerPid")
    positive(issuer.get("peerStartTicks"), "issuer.peerStartTicks")

    provider = exact_object(
        value["provider"],
        {
            "realProvider",
            "providerId",
            "profileSha256",
            "idempotencyLookupQualified",
        },
        "provider identity",
    )
    if not isinstance(provider, dict) or provider.get("realProvider") is not True:
        raise ReceiptError("receipt does not prove a real provider")
    bounded_text(provider.get("providerId"), "provider.providerId", 128)
    sha256(provider.get("profileSha256"), "provider.profileSha256")
    if provider.get("idempotencyLookupQualified") is not True:
        raise ReceiptError("provider negative/terminal lookup is not qualified")


def load_policy(path: Path, expected_digest: str) -> dict:
    raw = read_beneath(path.absolute().parent, path.name, MAX_JSON_BYTES)
    if digest(raw) != sha256(expected_digest, "expected policy digest"):
        raise ReceiptError("external admission policy changed after approval")
    if __package__:
        from .runtime_codex_evidence import json_bytes
    else:
        from runtime_codex_evidence import json_bytes
    policy = exact_object(
        json_bytes(raw),
        {
            "schema",
            "receiptKeySha256",
            "harnessSha256",
            "host",
            "agent",
            "issuer",
            "provider",
        },
        "external target policy",
    )
    if policy["schema"] != POLICY_SCHEMA:
        raise ReceiptError("unsupported external target policy")
    sha256(policy["receiptKeySha256"], "receipt key")
    sha256(policy["harnessSha256"], "policy harness")
    validate_identities(policy)
    return policy


def verify_receipt(
    path: Path,
    evidence_root: Path,
    public_key: Path,
    expected_source_sha: str,
    expected_source_tree: str,
    expected_harness_sha256: str,
    request_path: Path,
    expected_request_sha256: str,
    policy_path: Path,
    expected_policy_sha256: str,
    *,
    now_unix_ms: int | None = None,
) -> None:
    request = verify_request(request_path, expected_request_sha256)
    policy = load_policy(policy_path, expected_policy_sha256)
    receipt = exact_object(
        load_json(path),
        {
            "schema",
            "module",
            "sourceSha",
            "sourceTree",
            "harnessSha256",
            "host",
            "agent",
            "issuer",
            "provider",
            "faultMatrix",
            "performance",
            "canary",
            "rollback",
            "antiRollbackRecovery",
            "claims",
            "issuedAtUnixMs",
            "expiresAtUnixMs",
            "nonceSha256",
            "requestSha256",
            "canaryOperationPrefix",
            "workflowRun",
            "evidence",
            "signature",
        },
        "target-host receipt",
    )
    for name, expected in {
        "sourceSha": full_sha(expected_source_sha, "expected source"),
        "sourceTree": full_sha(expected_source_tree, "expected tree"),
        "harnessSha256": sha256(expected_harness_sha256, "expected harness"),
    }.items():
        if request[name] != expected or receipt[name] != expected:
            raise ReceiptError(f"{name} differs from the admitted request")
    if policy["harnessSha256"] != expected_harness_sha256:
        raise ReceiptError("harness differs from external target policy")
    for name in ("nonceSha256", "canaryOperationPrefix", "workflowRun"):
        if receipt[name] != request[name]:
            raise ReceiptError(f"{name} differs from this workflow request")
    if receipt["requestSha256"] != expected_request_sha256:
        raise ReceiptError("receipt belongs to another qualification request")
    for name in ("host", "agent", "issuer", "provider"):
        if receipt[name] != policy[name]:
            raise ReceiptError(
                f"{name} differs from independently supplied admission policy"
            )
    if receipt.get("schema") != SCHEMA or receipt.get("module") != "runtime.codex":
        raise ReceiptError("unsupported target-host receipt")
    if full_sha(receipt.get("sourceSha"), "sourceSha") != expected_source_sha:
        raise ReceiptError("receipt source SHA does not match the requested candidate")
    if full_sha(receipt.get("sourceTree"), "sourceTree") != expected_source_tree:
        raise ReceiptError("receipt source tree does not match the requested candidate")
    if sha256(receipt.get("harnessSha256"), "harnessSha256") != expected_harness_sha256:
        raise ReceiptError("unapproved target-host harness executed")

    validate_identities(receipt)

    faults = receipt.get("faultMatrix")
    if not isinstance(faults, dict) or set(faults) != REQUIRED_FAULTS:
        raise ReceiptError("target-host fault matrix is incomplete")
    for name, result in faults.items():
        result = exact_object(
            result, {"passed", "evidenceSha256", "observations"}, f"fault case {name}"
        )
        if result["passed"] is not True:
            raise ReceiptError(f"fault case did not pass: {name}")
        sha256(result.get("evidenceSha256"), f"faultMatrix.{name}.evidenceSha256")
        positive(result.get("observations"), f"faultMatrix.{name}.observations")

    performance = exact_object(
        receipt["performance"],
        {
            "samples",
            "latencies",
            "resources",
            "evidenceSha256",
        },
        "performance profile",
    )
    sha256(performance["evidenceSha256"], "performance evidence")
    if positive(performance.get("samples"), "performance.samples") < 30:
        raise ReceiptError("performance profile has fewer than 30 samples")
    latencies = performance.get("latencies")
    if not isinstance(latencies, dict) or set(latencies) != REQUIRED_LATENCIES:
        raise ReceiptError("latency profile is incomplete")
    for name, points in latencies.items():
        verify_percentiles(points, f"performance.latencies.{name}")
    resources = exact_object(
        performance["resources"],
        {
            "peakRssBytes",
            "peakCpuMillis",
            "maxOpenFiles",
            "journalGrowthBytes",
        },
        "resource profile",
    )
    for name in ("peakRssBytes", "peakCpuMillis", "maxOpenFiles", "journalGrowthBytes"):
        positive(resources.get(name), f"performance.resources.{name}")

    for section in ("canary", "rollback", "antiRollbackRecovery"):
        fields = {"passed", "evidenceSha256"}
        if section == "canary":
            fields |= {"operations", "duplicatePhysicalSends"}
        value = exact_object(receipt[section], fields, section)
        if value["passed"] is not True:
            raise ReceiptError(f"{section} did not pass")
        sha256(value.get("evidenceSha256"), f"{section}.evidenceSha256")
    if positive(receipt["canary"].get("operations"), "canary.operations") < 1:
        raise ReceiptError("canary contains no operations")
    if (
        type(receipt["canary"]["duplicatePhysicalSends"]) is not int
        or receipt["canary"]["duplicatePhysicalSends"] != 0
    ):
        raise ReceiptError("canary observed duplicate physical sends")

    claims = receipt.get("claims")
    expected_true = {
        "targetHostQualified",
        "realProviderQualified",
        "faultMatrixQualified",
        "performanceQualified",
        "canaryQualified",
        "rollbackQualified",
        "antiRollbackRecoveryQualified",
    }
    expected_false = {"independentAcceptance", "activation", "promotion", "release"}
    if not isinstance(claims, dict) or set(claims) != expected_true | expected_false:
        raise ReceiptError("claim boundary is incomplete or contains unknown claims")
    if any(claims[name] is not True for name in expected_true):
        raise ReceiptError("qualified target-host claim is false")
    if any(claims[name] is not False for name in expected_false):
        raise ReceiptError("target-host receipt illegally grants acceptance or release")

    issued = positive(receipt.get("issuedAtUnixMs"), "issuedAtUnixMs")
    expires = positive(receipt.get("expiresAtUnixMs"), "expiresAtUnixMs")
    if expires <= issued or expires - issued > 7 * 24 * 60 * 60 * 1000:
        raise ReceiptError("receipt validity window is invalid")
    sha256(receipt.get("nonceSha256"), "nonceSha256")

    retained = verify_evidence(receipt, evidence_root)
    referenced = {value["evidenceSha256"] for value in faults.values()} | {
        receipt[name]["evidenceSha256"]
        for name in ("performance", "canary", "rollback", "antiRollbackRecovery")
    }
    if not referenced <= retained:
        raise ReceiptError(
            "a qualification claim references evidence that was not retained"
        )
    verify_signature(receipt, public_key, policy["receiptKeySha256"])
    # Sample after every potentially slow evidence and signature read, so a
    # receipt cannot expire during verification and still be reported current.
    now = (
        int(time.time() * 1000)
        if now_unix_ms is None
        else positive(now_unix_ms, "verification time")
    )
    requested = request["requestedAtUnixMs"]
    if not now - MAX_REQUEST_AGE_MS <= requested <= now + CLOCK_SKEW_MS:
        raise ReceiptError("qualification request is stale or in the future")
    if not requested - CLOCK_SKEW_MS <= issued <= now + CLOCK_SKEW_MS or expires <= now:
        raise ReceiptError(
            "target-host receipt is expired, premature or predates this run"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--source-tree", required=True)
    parser.add_argument("--harness-sha256", required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--policy-sha256", required=True)
    args = parser.parse_args()
    try:
        verify_receipt(
            args.receipt,
            args.evidence_root,
            args.public_key,
            full_sha(args.source_sha, "expected sourceSha"),
            full_sha(args.source_tree, "expected sourceTree"),
            sha256(args.harness_sha256, "expected harnessSha256"),
            args.request,
            sha256(args.request_sha256, "expected requestSha256"),
            args.policy,
            sha256(args.policy_sha256, "expected policySha256"),
        )
        return 0
    except (ReceiptError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"runtime.codex target-host receipt error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
