"""Validate operator-report shapes with the actual Draft 2020-12 validator."""

import copy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator


class QuarantineReportSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        schema = json.loads(
            (
                root / "docs/modules/runtime.codex/quarantine-resolution-v1.schema.json"
            ).read_text()
        )
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)

    def setUp(self):
        self.report = {
            "schemaVersion": 1,
            "module": "runtime.codex",
            "operationId": "fixture-operation",
            "requestSha256": "a" * 64,
            "sourceAdmissionSha256": "b" * 64,
            "agentId": "fixture-agent",
            "agentGeneration": 1,
            "appServerSessionId": "fixture-session",
            "clientUserMessageId": "fixture-message",
            "decision": "confirmed_terminal",
            "retryDisposition": "never",
            "terminal": {
                "status": "completed",
                "turnId": "fixture-turn",
                "terminalResponseSha256": "c" * 64,
            },
            "evidence": [{"role": "provider_terminal_receipt", "sha256": "d" * 64}],
            "authority": {
                "signerId": "fixture-signer",
                "authorityEpoch": 1,
                "decisionRevision": 1,
                "issuedAtUnixMs": 1,
                "expiresAtUnixMs": 2,
                "nonce": "e" * 64,
            },
            "signature": {"algorithm": "ed25519", "value": "f" * 128},
        }

    def test_terminal_shape_requires_both_terminal_object_and_evidence_role(self):
        self.validator.validate(self.report)
        for terminal, role in (
            (None, "provider_terminal_receipt"),
            (self.report["terminal"], "operator_investigation"),
            (None, "operator_investigation"),
        ):
            changed = copy.deepcopy(self.report)
            changed["terminal"] = terminal
            changed["evidence"][0]["role"] = role
            with self.subTest(terminal=terminal, role=role):
                self.assertFalse(self.validator.is_valid(changed))

    def test_nonapplication_needs_a_qualified_oracle_role_and_new_operation(self):
        self.report.update(
            decision="proven_not_applied",
            terminal=None,
            retryDisposition="new_operation_only_after_proven_not_applied",
            replacementOperationId="fixture-new-operation",
        )
        for role in ("provider_idempotency_lookup", "network_admission_log"):
            self.report["evidence"][0]["role"] = role
            self.validator.validate(self.report)
        for role in ("operator_investigation", "app_server_history", "agentd_journal"):
            self.report["evidence"][0]["role"] = role
            with self.subTest(role=role):
                self.assertFalse(self.validator.is_valid(self.report))
        self.report["evidence"][0]["role"] = "provider_idempotency_lookup"
        self.report.pop("replacementOperationId")
        self.assertFalse(self.validator.is_valid(self.report))

    def test_permanent_quarantine_cannot_add_terminal_or_retry_authority(self):
        self.report.update(decision="permanent_quarantine", terminal=None)
        self.report["evidence"][0]["role"] = "operator_investigation"
        self.validator.validate(self.report)
        self.report["replacementOperationId"] = "unsafe-replacement"
        self.assertFalse(self.validator.is_valid(self.report))
        self.report.pop("replacementOperationId")
        self.report["authority"]["nonce"] = "0" * 64
        self.assertFalse(self.validator.is_valid(self.report))


if __name__ == "__main__":
    unittest.main()
