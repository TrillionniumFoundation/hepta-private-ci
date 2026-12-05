"""Committed claim checks do not execute or certify any qualification task."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from scripts import hepta_learning_artifacts_claims as claims
from scripts import hepta_learning_artifacts_qualification as qualification


class Findings:
    def __init__(self):
        self.items = []

    def add(self, code, message):
        self.items.append((code, message))

    def require(self, condition, code, message):
        if not condition:
            self.add(code, message)


class ArtifactClaimTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="learning-claim-fixture-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        source = Path(__file__).resolve().parent.parent
        self.status = json.loads((source / claims.STATUS_PATH).read_text())
        self.implementation = json.loads((source / claims.MAP_PATH).read_text())
        entry = self.root / "scripts/hepta-learning-artifacts-qualification.py"
        entry.parent.mkdir()
        entry.write_text("# fixture entry point, never executed\n")
        self.write()

    def write(self):
        for relative, value in (
            (claims.STATUS_PATH, self.status),
            (claims.MAP_PATH, self.implementation),
        ):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))

    def findings(self):
        findings = Findings()
        claims.verify_artifact_claim_state(self.root, findings)
        return findings.items

    def test_current_declarations_keep_execution_and_external_evidence_pending(self):
        self.assertEqual(self.findings(), [])
        self.assertEqual(
            self.status["qualificationPolicy"]["requiredTaskCount"],
            len(qualification.command_plan()),
        )
        self.assertEqual(
            self.status["qualificationPolicy"]["receiptSchema"], qualification.SCHEMA
        )
        self.assertEqual(
            self.status["dimensions"]["referenceHost"],
            "authenticated_in_process_api_under_qualification",
        )

    def test_committed_status_cannot_promote_or_prequalify_itself(self):
        original = copy.deepcopy(self.status)
        changes = (
            ("exactHeadQualification", "passed"),
            ("referenceHost", "reference_cli_only"),
            ("targetHostDurability", "qualified"),
            ("productionActivation", "active"),
            ("independentAcceptance", "accepted"),
            ("release", "released"),
        )
        for name, value in changes:
            self.status = copy.deepcopy(original)
            self.status["dimensions"][name] = value
            self.write()
            with self.subTest(name=name):
                self.assertTrue(self.findings())
        self.status = copy.deepcopy(original)
        self.status["unifiedComplete"] = True
        self.write()
        self.assertTrue(self.findings())

    def test_implementation_map_cannot_self_certify_external_authority(self):
        original = copy.deepcopy(self.implementation)
        for name in (
            "productionImplementation",
            "productExecutionProved",
            "independentAcceptance",
            "activation",
            "release",
        ):
            self.implementation = copy.deepcopy(original)
            self.implementation["claimBoundary"][name] = True
            self.write()
            with self.subTest(name=name):
                self.assertTrue(self.findings())
        self.implementation = copy.deepcopy(original)
        self.implementation["productionImplementation"] = True
        self.write()
        self.assertTrue(self.findings())

    def test_every_required_policy_field_is_present_and_exactly_typed(self):
        original = copy.deepcopy(self.status)
        for name, expected in claims.QUALIFICATION_POLICY.items():
            self.status = copy.deepcopy(original)
            self.status["qualificationPolicy"].pop(name)
            self.write()
            with self.subTest(name=name, kind="missing"):
                self.assertTrue(self.findings())
            self.status = copy.deepcopy(original)
            wrong = (
                int(expected)
                if type(expected) is bool
                else (str(expected) if type(expected) is int else "unbound")
            )
            self.status["qualificationPolicy"][name] = wrong
            self.write()
            with self.subTest(name=name, kind="changed"):
                self.assertTrue(self.findings())

    def test_map_cannot_add_a_unified_complete_state_beside_false_boundaries(self):
        for value in ("COMPLETE", "complete"):
            self.implementation["state"] = value
            self.write()
            with self.subTest(state=value):
                self.assertIn(
                    "artifact_unified_complete", [code for code, _ in self.findings()]
                )

    def test_missing_or_replaced_claim_inputs_do_not_pass(self):
        status = self.root / claims.STATUS_PATH
        status.unlink()
        self.assertTrue(self.findings())
        self.write()
        status.write_text("[]")
        self.assertTrue(self.findings())
        self.write()
        replacement = self.root / "other-status.json"
        status.replace(replacement)
        status.symlink_to(replacement)
        self.assertTrue(self.findings())


if __name__ == "__main__":
    unittest.main()
