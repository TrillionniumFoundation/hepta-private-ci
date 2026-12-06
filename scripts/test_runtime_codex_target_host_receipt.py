"""Temporary signed verifier fixtures; no target/provider qualification runs."""

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import runtime_codex_target_host_receipt as target
from scripts import runtime_codex_target_host as harness
from scripts.runtime_codex_evidence import (
    EvidenceError,
    canonical,
    digest,
    inventory_entry,
    json_bytes,
    read_beneath,
)


class TargetReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = tempfile.TemporaryDirectory(prefix="runtime-verifier-fixture-keys-")
        cls.key = Path(cls.keys.name) / "fixture-key.pem"
        cls.public = Path(cls.keys.name) / "fixture-public.pem"
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(cls.key)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "openssl",
                "pkey",
                "-in",
                str(cls.key),
                "-pubout",
                "-out",
                str(cls.public),
            ],
            check=True,
            capture_output=True,
        )
        cls.key_digest = digest(
            subprocess.check_output(
                ["openssl", "pkey", "-in", str(cls.key), "-pubout", "-outform", "DER"]
            )
        )

    @classmethod
    def tearDownClass(cls):
        cls.keys.cleanup()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="runtime-verifier-fixture-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        (self.evidence / "fixture-only.txt").write_text(
            "synthetic verifier evidence; no provider was contacted\n"
        )
        self.entry = inventory_entry(self.evidence, "fixture-only.txt")
        self.request = self.root / "request.json"
        self.request_digest = harness.prepare_request(
            self.request,
            "a" * 40,
            "b" * 40,
            "c" * 64,
            "fixture-only",
            {
                "repository": "fixtures/runtime",
                "runId": "123",
                "runAttempt": "1",
                "job": "qualify",
                "workflowSha": "f" * 40,
            },
        )
        request = json.loads(self.request.read_text())
        self.now = request["requestedAtUnixMs"]
        self.policy_value = {
            "schema": target.POLICY_SCHEMA,
            "receiptKeySha256": self.key_digest,
            "harnessSha256": "c" * 64,
            "host": {
                "architecture": "fixture-x64",
                "kernelRelease": "fixture-kernel",
                "machineIdSha256": "1" * 64,
                "bootIdSha256": "2" * 64,
                "imageSha256": "3" * 64,
            },
            "agent": {
                "agentId": "fixture-agent",
                "generation": 1,
                "binarySha256": "4" * 64,
                "controlSocketIdentitySha256": "5" * 64,
                "appServerSocketIdentitySha256": "6" * 64,
                "processId": 10,
                "processStartTicks": 11,
            },
            "issuer": {
                "signerId": "fixture-issuer",
                "verifyingKeySha256": "7" * 64,
                "authorityEpoch": 1,
                "revocationRevision": 1,
                "socketIdentitySha256": "8" * 64,
                "peerExecutableSha256": "9" * 64,
                "peerCgroupSha256": "a" * 64,
                "peerPid": 12,
                "peerStartTicks": 13,
            },
            "provider": {
                "realProvider": True,
                "providerId": "signed-fixture-only",
                "profileSha256": "b" * 64,
                "idempotencyLookupQualified": True,
            },
        }
        self.policy = self.root / "policy.json"
        self.policy.write_bytes(canonical(self.policy_value))
        self.policy_digest = digest(self.policy.read_bytes())
        self.receipt = {
            "schema": target.SCHEMA,
            "module": "runtime.codex",
            "sourceSha": "a" * 40,
            "sourceTree": "b" * 40,
            "harnessSha256": "c" * 64,
            **{
                name: copy.deepcopy(self.policy_value[name])
                for name in ("host", "agent", "issuer", "provider")
            },
            "faultMatrix": {
                name: {
                    "passed": True,
                    "evidenceSha256": self.entry["sha256"],
                    "observations": 1,
                }
                for name in target.REQUIRED_FAULTS
            },
            "performance": {
                "samples": 30,
                "evidenceSha256": self.entry["sha256"],
                "latencies": {
                    name: {"p50": 1, "p95": 2, "p99": 3}
                    for name in target.REQUIRED_LATENCIES
                },
                "resources": {
                    "peakRssBytes": 1,
                    "peakCpuMillis": 1,
                    "maxOpenFiles": 1,
                    "journalGrowthBytes": 1,
                },
            },
            "canary": {
                "passed": True,
                "evidenceSha256": self.entry["sha256"],
                "operations": 1,
                "duplicatePhysicalSends": 0,
            },
            "rollback": {"passed": True, "evidenceSha256": self.entry["sha256"]},
            "antiRollbackRecovery": {
                "passed": True,
                "evidenceSha256": self.entry["sha256"],
            },
            "claims": {
                **dict.fromkeys(
                    (
                        "targetHostQualified",
                        "realProviderQualified",
                        "faultMatrixQualified",
                        "performanceQualified",
                        "canaryQualified",
                        "rollbackQualified",
                        "antiRollbackRecoveryQualified",
                    ),
                    True,
                ),
                **dict.fromkeys(
                    ("independentAcceptance", "activation", "promotion", "release"),
                    False,
                ),
            },
            "issuedAtUnixMs": self.now,
            "expiresAtUnixMs": self.now + 60_000,
            "nonceSha256": request["nonceSha256"],
            "requestSha256": self.request_digest,
            "canaryOperationPrefix": request["canaryOperationPrefix"],
            "workflowRun": request["workflowRun"],
            "evidence": [self.entry],
        }
        self.path = self.root / "receipt.json"

    def sign(self, value=None, *, allow_nonfinite=False):
        value = copy.deepcopy(self.receipt if value is None else value)
        value.pop("signature", None)
        payload = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=allow_nonfinite,
        ).encode()
        payload_path = self.root / "fixture-payload.bin"
        payload_path.write_bytes(payload)
        signature = subprocess.check_output(
            [
                "openssl",
                "pkeyutl",
                "-sign",
                "-inkey",
                str(self.key),
                "-rawin",
                "-in",
                str(payload_path),
            ]
        )
        value["signature"] = {"algorithm": "ed25519", "value": signature.hex()}
        self.path.write_text(json.dumps(value, allow_nan=allow_nonfinite))

    def verify(self, *, now=None):
        return target.verify_receipt(
            self.path,
            self.evidence,
            self.public,
            "a" * 40,
            "b" * 40,
            "c" * 64,
            self.request,
            self.request_digest,
            self.policy,
            self.policy_digest,
            now_unix_ms=self.now if now is None else now,
        )

    def test_real_signature_and_complete_fixture_are_accepted(self):
        self.sign()
        self.verify()

    def test_expired_signed_receipt_rejects(self):
        self.receipt["issuedAtUnixMs"] = self.now - 1000
        self.receipt["expiresAtUnixMs"] = self.now - 1
        self.sign()
        with self.assertRaisesRegex(EvidenceError, "expired"):
            self.verify()

    def test_nonce_canary_and_run_identity_cannot_be_replayed(self):
        changes = {
            "nonceSha256": "d" * 64,
            "canaryOperationPrefix": "another-cohort",
            "workflowRun": {**self.receipt["workflowRun"], "runAttempt": "2"},
            "requestSha256": "e" * 64,
        }
        for name, value in changes.items():
            with self.subTest(name=name):
                changed = {**self.receipt, name: value}
                self.sign(changed)
                with self.assertRaises(EvidenceError):
                    self.verify()

    def test_claim_digest_must_name_retained_bytes(self):
        for name in (
            "provider_ack_loss",
            "performance",
            "canary",
            "rollback",
            "antiRollbackRecovery",
        ):
            with self.subTest(name=name):
                changed = copy.deepcopy(self.receipt)
                section = (
                    changed["faultMatrix"][name]
                    if name == "provider_ack_loss"
                    else changed[name]
                )
                section["evidenceSha256"] = "d" * 64
                self.sign(changed)
                with self.assertRaisesRegex(EvidenceError, "not retained"):
                    self.verify()

    def test_signed_host_agent_issuer_and_provider_must_match_external_policy(self):
        for section, field, value in (
            ("host", "bootIdSha256", "f" * 64),
            ("agent", "generation", 2),
            ("issuer", "authorityEpoch", 2),
            ("provider", "providerId", "another-provider"),
        ):
            with self.subTest(section=section):
                changed = copy.deepcopy(self.receipt)
                changed[section][field] = value
                self.sign(changed)
                with self.assertRaisesRegex(EvidenceError, "admission policy"):
                    self.verify()

    def test_admission_request_and_policy_cannot_change_after_hash_binding(self):
        self.sign()
        for path in (self.request, self.policy):
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.subTest(path=path.name), self.assertRaises(EvidenceError):
                self.verify()
            path.write_bytes(original)
        self.verify()

    def test_parent_symlink_and_hardlink_evidence_reject(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "fixture-only.txt").write_bytes(
            (self.evidence / "fixture-only.txt").read_bytes()
        )
        (self.evidence / "alias").symlink_to(outside, target_is_directory=True)
        self.receipt["evidence"][0] = {**self.entry, "path": "alias/fixture-only.txt"}
        self.sign()
        with self.assertRaises((EvidenceError, OSError)):
            self.verify()
        self.receipt["evidence"][0] = self.entry
        os.link(self.evidence / "fixture-only.txt", self.evidence / "hardlink")
        self.sign()
        with self.assertRaisesRegex(EvidenceError, "one link"):
            self.verify()

    def test_noncanonical_paths_and_changed_bytes_reject(self):
        for value in (
            "../fixture-only.txt",
            "/tmp/fixture-only.txt",
            "./fixture-only.txt",
            "a//b",
            "a\\b",
            ".",
        ):
            changed = copy.deepcopy(self.receipt)
            changed["evidence"][0]["path"] = value
            self.sign(changed)
            with self.subTest(path=value), self.assertRaises((EvidenceError, OSError)):
                self.verify()
        self.sign()
        (self.evidence / "fixture-only.txt").write_text("changed")
        with self.assertRaisesRegex(EvidenceError, "exact byte binding"):
            self.verify()

    def test_signed_nonfinite_metrics_bool_counts_and_missing_cases_reject(self):
        for value in (float("nan"), float("inf"), -1, True):
            changed = copy.deepcopy(self.receipt)
            changed["performance"]["latencies"]["first_token_ms"]["p50"] = value
            self.sign(changed, allow_nonfinite=True)
            with self.subTest(value=value), self.assertRaises(EvidenceError):
                self.verify()
        self.receipt["canary"]["duplicatePhysicalSends"] = False
        self.sign()
        with self.assertRaises(EvidenceError):
            self.verify()
        self.receipt["canary"]["duplicatePhysicalSends"] = 0
        self.receipt["faultMatrix"].pop("disk_full")
        self.sign()
        with self.assertRaisesRegex(EvidenceError, "incomplete"):
            self.verify()

    def test_malformed_inventory_paths_reject_without_entering_file_io(self):
        for value in ({}, [], True, 1, None):
            changed = copy.deepcopy(self.receipt)
            changed["evidence"][0]["path"] = value
            self.sign(changed)
            with self.subTest(value=value), self.assertRaises(EvidenceError):
                self.verify()

    def test_changed_external_policy_rejects_before_harness_open(self):
        self.policy.write_bytes(self.policy.read_bytes() + b"\n")
        with (
            patch.object(harness, "open_harness") as opened,
            self.assertRaisesRegex(EvidenceError, "policy changed"),
        ):
            harness.execute_harness(
                Path("/unopened"),
                self.request,
                self.request_digest,
                self.policy,
                self.policy_digest,
                self.root / "new-evidence",
                "RUN_REAL_RUNTIME_CODEX_EFFECTS",
                self.root,
            )
        opened.assert_not_called()

    def test_harness_rechecks_request_time_after_preparation_before_exec(self):
        source = self.root / "source"
        source.mkdir()
        (source / "input.txt").write_text("actual candidate fixture\n")
        for arguments in (
            ("init", "-q"),
            ("config", "user.name", "qualification fixture"),
            ("config", "user.email", "fixture@example.invalid"),
            ("add", "."),
            ("commit", "-qm", "candidate"),
        ):
            subprocess.run(
                ["git", "-C", str(source), *arguments], check=True, capture_output=True
            )
        source_sha = subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
        ).strip()
        source_tree = subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD^{tree}"], text=True
        ).strip()
        self.request.unlink()
        self.request_digest = harness.prepare_request(
            self.request,
            source_sha,
            source_tree,
            "c" * 64,
            "fixture-only",
            self.receipt["workflowRun"],
        )
        requested = json.loads(self.request.read_text())["requestedAtUnixMs"]
        harmless_file = self.root / "opened-harness-fixture"
        harmless_file.write_text("never executed\n")

        for elapsed in (target.MAX_REQUEST_AGE_MS, target.MAX_REQUEST_AGE_MS + 1):
            with self.subTest(elapsed=elapsed):
                clock = [requested]

                def prepare_descriptor(*_args):
                    clock[0] = requested + elapsed
                    return os.open(harmless_file, os.O_RDONLY)

                with (
                    patch.object(
                        harness, "open_harness", side_effect=prepare_descriptor
                    ),
                    patch.object(
                        harness.time,
                        "time_ns",
                        side_effect=lambda: clock[0] * 1_000_000,
                    ),
                    patch.object(harness.os, "chdir"),
                    patch.object(harness.os, "execve") as execute,
                ):
                    arguments = (
                        harmless_file,
                        self.request,
                        self.request_digest,
                        self.policy,
                        self.policy_digest,
                        self.root / f"evidence-{elapsed}",
                        "RUN_REAL_RUNTIME_CODEX_EFFECTS",
                        source,
                    )
                    if elapsed == target.MAX_REQUEST_AGE_MS:
                        harness.execute_harness(*arguments)
                        execute.assert_called_once()
                        self.assertIn(source_sha, execute.call_args.args[1])
                    else:
                        with self.assertRaisesRegex(
                            EvidenceError, "expired during harness preparation"
                        ):
                            harness.execute_harness(*arguments)
                        execute.assert_not_called()

    def test_cryptographic_tampering_and_release_claim_reject(self):
        self.sign()
        value = json.loads(self.path.read_text())
        value["performance"]["samples"] += 1
        self.path.write_text(json.dumps(value))
        with self.assertRaisesRegex(EvidenceError, "signature verification failed"):
            self.verify()
        self.receipt["claims"]["release"] = True
        self.sign()
        with self.assertRaisesRegex(EvidenceError, "illegally grants"):
            self.verify()

    def test_time_is_sampled_after_signature_and_evidence_reads(self):
        self.sign()
        actual = target.verify_signature
        clock = [self.now]

        def expire_after_signature(*args):
            actual(*args)
            clock[0] = self.receipt["expiresAtUnixMs"]

        with (
            patch.object(
                target, "verify_signature", side_effect=expire_after_signature
            ),
            patch.object(target.time, "time", side_effect=lambda: clock[0] / 1000),
        ):
            with self.assertRaisesRegex(EvidenceError, "expired"):
                target.verify_receipt(
                    self.path,
                    self.evidence,
                    self.public,
                    "a" * 40,
                    "b" * 40,
                    "c" * 64,
                    self.request,
                    self.request_digest,
                    self.policy,
                    self.policy_digest,
                )

    def test_new_requests_are_exclusive_and_nonces_are_distinct(self):
        with self.assertRaises(FileExistsError):
            harness.prepare_request(
                self.request,
                "a" * 40,
                "b" * 40,
                "c" * 64,
                "fixture",
                self.receipt["workflowRun"],
            )
        other = self.root / "request-2.json"
        harness.prepare_request(
            other, "a" * 40, "b" * 40, "c" * 64, "fixture", self.receipt["workflowRun"]
        )
        self.assertNotEqual(
            json.loads(other.read_text())["nonceSha256"], self.receipt["nonceSha256"]
        )

    def test_external_harness_rejects_before_contact_on_missing_confirmation(self):
        with (
            patch.object(harness, "open_harness") as opened,
            self.assertRaisesRegex(EvidenceError, "confirmation"),
        ):
            harness.execute_harness(
                Path("/unopened"),
                self.request,
                self.request_digest,
                self.policy,
                self.policy_digest,
                self.root / "new-evidence",
                "",
                self.root,
            )
        opened.assert_not_called()


class BoundedEvidenceTests(unittest.TestCase):
    def test_json_duplicate_keys_nonfinite_tokens_and_overflow_reject(self):
        for data in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1e309}'):
            with self.subTest(data=data), self.assertRaises(EvidenceError):
                json_bytes(data)

    def test_fifo_and_symlink_root_do_not_block_or_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            os.mkfifo(root / "fifo")
            with self.assertRaises(EvidenceError):
                read_beneath(root, "fifo")
            (root / "inner").mkdir()
            (root / "inner/file").write_bytes(b"data")
            (root / "alias").symlink_to(root / "inner", target_is_directory=True)
            with self.assertRaises(OSError):
                read_beneath(root / "alias", "file")


if __name__ == "__main__":
    unittest.main()
