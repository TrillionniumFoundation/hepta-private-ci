from pathlib import Path
import hashlib
import json
import tempfile
import unittest
from unittest import mock

from control_engineering_v2 import product_gate


CANONICAL_REGISTRY = """{
  "schema": "hepta.work-package-registry.v4",
  "schemaVersion": 4,
  "documentClass": "canonical_registry",
  "packages": [
    {
      "id": "ECP-1-ENGINEERING-CONTROL-PLANE",
      "module": "control.engineering",
      "state": "source_implemented",
      "authorityDelta": "none",
      "developmentAfter": [
        "DOC-2-DEFAULT-BRANCH-SELECTION"
      ],
      "activationAfter": ["DOC-2-DEFAULT-BRANCH-SELECTION"],
      "owner": "developer-productivity",
      "deputy": "architecture",
      "sourceMutationAllowed": true,
      "allowedWritePaths": ["tools/hepta-engineering-control/**"]
    }
  ]
}
"""
CANONICAL_PATH = product_gate.CANONICAL_WORK_PACKAGE_PATH.as_posix()
CANONICAL_BLOB = "9" * 40
SOURCE = "a" * 40


class ProductGateTests(unittest.TestCase):
    def write_canonical_registry(self, root: Path) -> None:
        target = root / "docs" / "delivery" / "WORK_PACKAGES.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(CANONICAL_REGISTRY, encoding="utf-8")

    def identity(
        self,
        *,
        event_name="pull_request",
        lane="base-merge",
        pull_request_number=780,
    ):
        return {
            "repository_full_name": product_gate.EXPECTED_REPOSITORY,
            "repository_id": product_gate.EXPECTED_REPOSITORY_ID,
            "workflow_ref": (
                product_gate.EXPECTED_REPOSITORY
                + "/.github/workflows/hepta-consolidated-source.yml@refs/pull/780/merge"
            ),
            "job_name": product_gate.EXPECTED_JOB,
            "run_id": 1,
            "run_attempt": 1,
            "event_name": event_name,
            "lane": lane,
            "pull_request_number": pull_request_number,
        }

    def product_receipt(self, lane: str) -> dict[str, object]:
        source = "a" * 40
        base = "b" * 40
        merge = "c" * 40
        source_tree = "e" * 40
        merge_tree = "d" * 40
        receipt = {
            "schema": product_gate.PRODUCT_EXECUTION_SCHEMA,
            "mode": lane,
            "ciIdentity": {
                "repository": product_gate.EXPECTED_REPOSITORY,
                "repositoryId": product_gate.EXPECTED_REPOSITORY_ID,
                "workflowRef": (
                    product_gate.EXPECTED_REPOSITORY
                    + "/.github/workflows/hepta-consolidated-source.yml@refs/pull/780/merge"
                ),
                "job": product_gate.EXPECTED_JOB,
                "runId": 42,
                "runAttempt": 3,
                "eventName": "pull_request",
                "executionLane": lane,
                "pullRequestNumber": 780,
            },
            "sourceSha": source,
            "sourceTree": source_tree,
            "testedSha": source if lane == "source-head" else merge,
            "testedTree": source_tree if lane == "source-head" else merge_tree,
            "orderedParents": ["f" * 40] if lane == "source-head" else [base, source],
            "canonicalWorkPackage": {
                "path": CANONICAL_PATH,
                "schema": "hepta.work-package-registry.v4",
                "schemaVersion": 4,
                "packageId": product_gate.CANONICAL_ENGINEERING_PACKAGE,
                "blobOid": CANONICAL_BLOB,
                "registryDigest": "1" * 64,
                "packageDigest": "2" * 64,
                "state": "source_implemented",
                "authorityDelta": "none",
                "owner": "developer-productivity",
                "deputy": "architecture",
                "sourceMutationAllowed": True,
                "allowedWritePaths": ["tools/hepta-engineering-control/**"],
                "developmentAfter": [
                    "DOC-2-DEFAULT-BRANCH-SELECTION",
                ],
                "activationAfter": ["DOC-2-DEFAULT-BRANCH-SELECTION"],
            },
            "plan": {
                "assignments": [
                    {"package_id": "control.engineering.repository-product-gate"}
                ],
                "runtime_authority": False,
                "merge_authority": False,
                "release_authority": False,
            },
            "auditAnchor": {"sequence": 1, "eventDigest": "3" * 64},
            "workerLifecycle": {
                "registrationDigest": "4" * 64,
                "leaseId": "lease-a",
                "claimId": "claim-a",
                "completedState": "completed_observed",
                "reopenedState": "completed_observed",
                "resultDigest": "5" * 64,
                "completionObservationDigest": "6" * 64,
                "independentlyObservedCompletion": False,
                "completionEvidenceClass": "ci_reference_hmac_fixture",
                "trustClass": "ci_reference_hmac_fixture",
                "initialStartupRecovery": {
                    "observed_unix_ns": 1,
                    "heartbeat_expired_claims": [],
                    "reconciled_claims": [],
                    "active_claims": [],
                    "awaiting_completion_claims": [],
                    "active_capacity_reservations": 0,
                },
                "startupRecovery": {
                    "observed_unix_ns": 1,
                    "heartbeat_expired_claims": [],
                    "reconciled_claims": [],
                    "active_claims": [],
                    "awaiting_completion_claims": [],
                    "active_capacity_reservations": 0,
                },
                "reopenedStartupRecovery": {
                    "observed_unix_ns": 1,
                    "heartbeat_expired_claims": [],
                    "reconciled_claims": [],
                    "active_claims": [],
                    "awaiting_completion_claims": [],
                    "active_capacity_reservations": 0,
                },
            },
            "integrationReconciliation": {
                "queueGenerationId": "queue-a",
                "baseCommit": base,
                "baseTree": "7" * 40,
                "state": "ready_external_merge",
                "terminalState": "terminal_merged",
                "reopenedTerminalState": "terminal_merged",
                "contextDigest": "8" * 64,
                "mergeAuthority": False,
                "observationEvidenceClass": "ci_reference_digest_fixture",
                "externalObservationProved": False,
            },
            "productCallerComposed": True,
            "workerLifecycleFixtureExecuted": True,
            "integrationReconciliationFixtureExecuted": True,
            "reopenRecoveryFixtureExecuted": True,
            "independentCompletionProved": False,
            "externalIntegrationObservationProved": False,
            "productTestsUpstreamRequired": True,
            "runtimeAuthority": False,
            "mergeAuthority": False,
            "activationAuthority": False,
            "promotionAuthority": False,
            "releaseAuthority": False,
            "externalEffectAuthority": False,
        }
        receipt["receiptDigest"] = hashlib.sha256(
            json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return receipt

    def test_pull_request_product_caller_executes_full_lifecycle_and_reconciliation(
        self,
    ):
        source = "a" * 40
        base = "b" * 40
        merge = "c" * 40
        merge_tree = "d" * 40
        source_tree = "e" * 40
        calls = {
            ("rev-parse", "HEAD"): merge,
            ("rev-parse", "HEAD^{tree}"): merge_tree,
            ("rev-parse", f"{source}^{{tree}}"): source_tree,
            ("rev-parse", f"{base}^{{tree}}"): "7" * 40,
            ("show", "-s", "--format=%P", "HEAD"): f"{base} {source}",
            ("rev-parse", f"HEAD:{CANONICAL_PATH}"): CANONICAL_BLOB,
        }
        with (
            mock.patch.object(
                product_gate,
                "_git",
                side_effect=lambda _root, *args: calls[args],
            ),
            mock.patch.object(
                product_gate,
                "_git_bytes",
                return_value=CANONICAL_REGISTRY.encode("utf-8"),
            ),
            mock.patch(
                "control_engineering_v2.orchestration._git",
                side_effect=lambda _root, *args: {
                    ("rev-parse", "HEAD"): merge,
                    ("rev-parse", "HEAD^{tree}"): merge_tree,
                    (
                        "status",
                        "--porcelain=v2",
                        "--untracked-files=all",
                    ): "",
                    ("config", "--get", "remote.origin.url"): (
                        "https://github.com/TrillionniumFoundation/hepta-private-ci.git"
                    ),
                }[args],
            ),
        ):
            with tempfile.TemporaryDirectory() as temp:
                self.write_canonical_registry(Path(temp))
                receipt = product_gate.build_product_receipt(
                    Path(temp),
                    source_sha=source,
                    base_sha=base,
                    **self.identity(),
                )
        self.assertTrue(receipt["productCallerComposed"])
        self.assertEqual(
            receipt["plan"]["assignments"][0]["package_id"],
            "control.engineering.repository-product-gate",
        )
        self.assertEqual(receipt["orderedParents"], [base, source])
        self.assertEqual(
            receipt["canonicalWorkPackage"]["packageId"],
            "ECP-1-ENGINEERING-CONTROL-PLANE",
        )
        self.assertEqual(receipt["canonicalWorkPackage"]["blobOid"], CANONICAL_BLOB)
        self.assertEqual(
            receipt["canonicalWorkPackage"]["developmentAfter"],
            [
                "DOC-2-DEFAULT-BRANCH-SELECTION",
            ],
        )
        self.assertTrue(receipt["workerLifecycleFixtureExecuted"])
        self.assertEqual(
            receipt["workerLifecycle"]["initialStartupRecovery"][
                "active_capacity_reservations"
            ],
            0,
        )
        self.assertEqual(
            receipt["workerLifecycle"]["reopenedState"], "completed_observed"
        )
        self.assertTrue(receipt["integrationReconciliationFixtureExecuted"])
        self.assertEqual(
            receipt["integrationReconciliation"]["reopenedTerminalState"],
            "terminal_merged",
        )
        self.assertTrue(receipt["reopenRecoveryFixtureExecuted"])
        self.assertFalse(receipt["mergeAuthority"])
        self.assertFalse(receipt["releaseAuthority"])

    def test_pull_request_source_head_product_caller_executes_same_full_path(self):
        source = "a" * 40
        base = "b" * 40
        source_tree = "e" * 40
        calls = {
            ("rev-parse", "HEAD"): source,
            ("rev-parse", "HEAD^{tree}"): source_tree,
            ("rev-parse", f"{source}^{{tree}}"): source_tree,
            ("rev-parse", f"{base}^{{tree}}"): "7" * 40,
            ("show", "-s", "--format=%P", "HEAD"): "f" * 40,
            ("rev-parse", f"HEAD:{CANONICAL_PATH}"): CANONICAL_BLOB,
        }
        with (
            mock.patch.object(
                product_gate,
                "_git",
                side_effect=lambda _root, *args: calls[args],
            ),
            mock.patch.object(
                product_gate,
                "_git_bytes",
                return_value=CANONICAL_REGISTRY.encode("utf-8"),
            ),
            mock.patch(
                "control_engineering_v2.orchestration._git",
                side_effect=lambda _root, *args: {
                    ("rev-parse", "HEAD"): source,
                    ("rev-parse", "HEAD^{tree}"): source_tree,
                    (
                        "status",
                        "--porcelain=v2",
                        "--untracked-files=all",
                    ): "",
                    ("config", "--get", "remote.origin.url"): (
                        "https://github.com/TrillionniumFoundation/hepta-private-ci.git"
                    ),
                }[args],
            ),
        ):
            with tempfile.TemporaryDirectory() as temp:
                self.write_canonical_registry(Path(temp))
                receipt = product_gate.build_product_receipt(
                    Path(temp),
                    source_sha=source,
                    base_sha=base,
                    **self.identity(lane="source-head"),
                )
        self.assertEqual(receipt["mode"], "source-head")
        self.assertEqual(receipt["testedSha"], source)
        self.assertEqual(receipt["ciIdentity"]["executionLane"], "source-head")
        self.assertTrue(receipt["productCallerComposed"])

    def test_source_push_requires_exact_head(self):
        source = "a" * 40
        calls = {
            ("rev-parse", "HEAD"): "f" * 40,
            ("rev-parse", "HEAD^{tree}"): "d" * 40,
            ("rev-parse", f"{source}^{{tree}}"): "e" * 40,
            ("show", "-s", "--format=%P", "HEAD"): "",
        }
        with mock.patch.object(
            product_gate,
            "_git",
            side_effect=lambda _root, *args: calls[args],
        ):
            with self.assertRaisesRegex(ValueError, "source_head_mismatch"):
                product_gate.build_product_receipt(
                    ".",
                    source_sha=source,
                    base_sha=None,
                    **self.identity(
                        event_name="push",
                        lane="source-head",
                        pull_request_number=0,
                    ),
                )

    def test_base_merge_lane_is_invalid_on_push(self):
        with self.assertRaisesRegex(ValueError, "execution_lane_event_mismatch"):
            product_gate.build_product_receipt(
                ".",
                source_sha="a" * 40,
                base_sha="b" * 40,
                **self.identity(
                    event_name="push",
                    lane="base-merge",
                    pull_request_number=0,
                ),
            )

    def test_github_review_observation_binds_real_numeric_identity_without_acceptance(
        self,
    ):
        reviews = [
            {
                "id": 42,
                "user": {"id": 9001, "login": "reviewer-a"},
                "state": "APPROVED",
                "commit_id": SOURCE,
                "submitted_at": "2026-09-20T00:00:00Z",
            }
        ]
        observed = product_gate.bind_github_review_observations(
            reviews,
            expected_head_sha=SOURCE,
        )
        self.assertEqual(observed["observations"][0]["reviewerUserId"], 9001)
        self.assertTrue(observed["observations"][0]["currentHead"])
        self.assertFalse(observed["independentAcceptance"])
        self.assertFalse(observed["mergeAuthority"])

    def test_missing_canonical_work_package_registry_fails_closed(self):
        source = "a" * 40
        source_tree = "e" * 40
        calls = {
            ("rev-parse", "HEAD"): source,
            ("rev-parse", "HEAD^{tree}"): source_tree,
            ("rev-parse", f"{source}^{{tree}}"): source_tree,
            ("show", "-s", "--format=%P", "HEAD"): "f" * 40,
            ("rev-parse", f"HEAD:{CANONICAL_PATH}"): CANONICAL_BLOB,
        }
        with (
            mock.patch.object(
                product_gate,
                "_git",
                side_effect=lambda _root, *args: calls[args],
            ),
            mock.patch.object(
                product_gate,
                "_git_bytes",
                side_effect=ValueError("git_read_failed"),
            ),
        ):
            with tempfile.TemporaryDirectory() as temp:
                with self.assertRaisesRegex(
                    ValueError, "canonical_work_package_registry_unavailable"
                ):
                    product_gate.build_product_receipt(
                        Path(temp),
                        source_sha=source,
                        base_sha="b" * 40,
                        **self.identity(lane="source-head"),
                    )

    def test_tampered_canonical_engineering_package_fails_closed(self):
        source = "a" * 40
        source_tree = "e" * 40
        calls = {
            ("rev-parse", "HEAD"): source,
            ("rev-parse", "HEAD^{tree}"): source_tree,
            ("rev-parse", f"{source}^{{tree}}"): source_tree,
            ("show", "-s", "--format=%P", "HEAD"): "f" * 40,
            ("rev-parse", f"HEAD:{CANONICAL_PATH}"): CANONICAL_BLOB,
        }
        with (
            mock.patch.object(
                product_gate,
                "_git",
                side_effect=lambda _root, *args: calls[args],
            ),
            mock.patch.object(
                product_gate,
                "_git_bytes",
                return_value=CANONICAL_REGISTRY.replace(
                    '"authorityDelta": "none"', '"authorityDelta": "merge"'
                ).encode("utf-8"),
            ),
        ):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                with self.assertRaisesRegex(
                    ValueError, "canonical_engineering_package_binding"
                ):
                    product_gate.build_product_receipt(
                        root,
                        source_sha=source,
                        base_sha="b" * 40,
                        **self.identity(lane="source-head"),
                    )

    def test_product_receipt_pair_binds_both_exact_lanes(self):
        source = self.product_receipt("source-head")
        merge = self.product_receipt("base-merge")
        pair = product_gate.verify_product_receipt_pair(
            source,
            merge,
            expected_repository=product_gate.EXPECTED_REPOSITORY,
            expected_repository_id=product_gate.EXPECTED_REPOSITORY_ID,
            expected_run_id=42,
            expected_run_attempt=3,
            expected_source_sha="a" * 40,
            expected_base_sha="b" * 40,
            expected_pull_request_number=780,
        )
        self.assertEqual(pair["schema"], product_gate.PRODUCT_RECEIPT_PAIR_SCHEMA)
        self.assertEqual(pair["sourceProductReceiptDigest"], source["receiptDigest"])
        self.assertEqual(pair["mergeProductReceiptDigest"], merge["receiptDigest"])
        self.assertEqual(pair["canonicalWorkPackageBlobOid"], CANONICAL_BLOB)
        self.assertFalse(pair["mergeAuthority"])
        self.assertEqual(
            pair["readinessReceiptSetDigest"],
            hashlib.sha256(
                json.dumps(
                    {
                        "baseMerge": merge["receiptDigest"],
                        "sourceHead": source["receiptDigest"],
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
        )

    def test_product_receipt_pair_rejects_tamper_and_lane_drift(self):
        source = self.product_receipt("source-head")
        merge = self.product_receipt("base-merge")
        source["schema"] = "hepta.control-engineering-product-execution.v4"
        source["receiptDigest"] = hashlib.sha256(
            json.dumps(
                {key: value for key, value in source.items() if key != "receiptDigest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaisesRegex(ValueError, "product_receipt_identity"):
            product_gate.verify_product_receipt_pair(
                source,
                merge,
                expected_repository=product_gate.EXPECTED_REPOSITORY,
                expected_repository_id=product_gate.EXPECTED_REPOSITORY_ID,
                expected_run_id=42,
                expected_run_attempt=3,
                expected_source_sha="a" * 40,
                expected_base_sha="b" * 40,
                expected_pull_request_number=780,
            )

        source = self.product_receipt("source-head")
        merge = self.product_receipt("base-merge")
        source["testedTree"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "product_receipt_digest_mismatch"):
            product_gate.verify_product_receipt_pair(
                source,
                merge,
                expected_repository=product_gate.EXPECTED_REPOSITORY,
                expected_repository_id=product_gate.EXPECTED_REPOSITORY_ID,
                expected_run_id=42,
                expected_run_attempt=3,
                expected_source_sha="a" * 40,
                expected_base_sha="b" * 40,
                expected_pull_request_number=780,
            )

        source = self.product_receipt("source-head")
        merge = self.product_receipt("base-merge")
        merge["canonicalWorkPackage"]["blobOid"] = "8" * 40
        merge["receiptDigest"] = hashlib.sha256(
            json.dumps(
                {key: value for key, value in merge.items() if key != "receiptDigest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaisesRegex(ValueError, "product_receipt_pair_canonical_drift"):
            product_gate.verify_product_receipt_pair(
                source,
                merge,
                expected_repository=product_gate.EXPECTED_REPOSITORY,
                expected_repository_id=product_gate.EXPECTED_REPOSITORY_ID,
                expected_run_id=42,
                expected_run_attempt=3,
                expected_source_sha="a" * 40,
                expected_base_sha="b" * 40,
                expected_pull_request_number=780,
            )

    def test_workflow_identity_rejects_foreign_repository_and_path_suffix(self):
        for workflow in (
            "attacker/repository/.github/workflows/hepta-consolidated-source.yml@refs/heads/main",
            product_gate.EXPECTED_REPOSITORY
            + "/.github/workflows/hepta-consolidated-source.yml.evil@refs/heads/main",
        ):
            with self.subTest(workflow=workflow):
                identity = self.identity(lane="source-head")
                identity["workflow_ref"] = workflow
                with self.assertRaisesRegex(ValueError, "workflow_identity_mismatch"):
                    product_gate.build_product_receipt(
                        ".", source_sha="a" * 40, base_sha="b" * 40, **identity
                    )

    def test_workflow_identity_matches_the_expected_repository_and_path(self):
        prefix = (
            product_gate.EXPECTED_REPOSITORY + product_gate.EXPECTED_WORKFLOW_SUFFIX
        )
        for ref in (
            "refs/heads/main",
            "refs/heads/review/ordinary",
            "refs/pull/780/merge",
        ):
            with self.subTest(ref=ref):
                self.assertTrue(
                    product_gate._workflow_identity(
                        prefix + "@" + ref, product_gate.EXPECTED_REPOSITORY
                    )
                )
        with mock.patch.object(product_gate, "_git") as git:
            identity = self.identity(lane="source-head")
            identity["workflow_ref"] = (
                "example/other-repository"
                + product_gate.EXPECTED_WORKFLOW_SUFFIX
                + "@refs/heads/main"
            )
            with self.assertRaisesRegex(ValueError, "workflow_identity_mismatch"):
                product_gate.build_product_receipt(
                    ".", source_sha="a" * 40, base_sha="b" * 40, **identity
                )
            git.assert_not_called()

    def test_product_pair_binds_one_workflow_ref_and_its_pull_request(self):
        for source_ref, merge_ref, accepted in (
            ("refs/heads/main", "refs/pull/780/merge", False),
            ("refs/pull/781/merge", "refs/pull/781/merge", False),
            ("refs/heads/main", "refs/heads/main", True),
            ("refs/pull/780/merge", "refs/pull/780/merge", True),
        ):
            with self.subTest(source_ref=source_ref, merge_ref=merge_ref):
                source = self.product_receipt("source-head")
                merge = self.product_receipt("base-merge")
                for receipt, ref in ((source, source_ref), (merge, merge_ref)):
                    receipt["ciIdentity"]["workflowRef"] = (
                        product_gate.EXPECTED_REPOSITORY
                        + product_gate.EXPECTED_WORKFLOW_SUFFIX
                        + "@"
                        + ref
                    )
                    receipt["receiptDigest"] = hashlib.sha256(
                        json.dumps(
                            {
                                key: value
                                for key, value in receipt.items()
                                if key != "receiptDigest"
                            },
                            sort_keys=True,
                            separators=(",", ":"),
                        ).encode("utf-8")
                    ).hexdigest()
                arguments = {
                    "expected_repository": product_gate.EXPECTED_REPOSITORY,
                    "expected_repository_id": product_gate.EXPECTED_REPOSITORY_ID,
                    "expected_run_id": 42,
                    "expected_run_attempt": 3,
                    "expected_source_sha": "a" * 40,
                    "expected_base_sha": "b" * 40,
                    "expected_pull_request_number": 780,
                }
                if accepted:
                    pair = product_gate.verify_product_receipt_pair(
                        source, merge, **arguments
                    )
                    self.assertEqual(pair["runId"], 42)
                else:
                    with self.assertRaisesRegex(
                        ValueError, "product_receipt_pair_workflow_identity"
                    ):
                        product_gate.verify_product_receipt_pair(
                            source, merge, **arguments
                        )

    def test_product_pair_requires_positive_integer_ci_identities(self):
        arguments = {
            "expected_repository": product_gate.EXPECTED_REPOSITORY,
            "expected_repository_id": product_gate.EXPECTED_REPOSITORY_ID,
            "expected_run_id": 42,
            "expected_run_attempt": 3,
            "expected_source_sha": "a" * 40,
            "expected_base_sha": "b" * 40,
            "expected_pull_request_number": 780,
        }
        for field, invalid in (
            ("expected_run_id", 0),
            ("expected_run_attempt", True),
            ("expected_pull_request_number", 780.0),
        ):
            with self.subTest(field=field):
                with self.assertRaisesRegex(
                    ValueError, "product_receipt_pair_ci_identity"
                ):
                    product_gate.verify_product_receipt_pair(
                        self.product_receipt("source-head"),
                        self.product_receipt("base-merge"),
                        **{**arguments, field: invalid},
                    )
        source = self.product_receipt("source-head")
        source["ciIdentity"]["runId"] = 42.0
        source["receiptDigest"] = hashlib.sha256(
            json.dumps(
                {key: value for key, value in source.items() if key != "receiptDigest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaisesRegex(ValueError, "product_receipt_pair_ci_identity"):
            product_gate.verify_product_receipt_pair(
                source, self.product_receipt("base-merge"), **arguments
            )

    def test_ci_identity_mismatch_fails_closed(self):
        identity = self.identity()
        identity["repository_id"] = 0
        with self.assertRaisesRegex(ValueError, "repository_id_mismatch"):
            product_gate.build_product_receipt(
                ".",
                source_sha="a" * 40,
                base_sha="b" * 40,
                **identity,
            )


if __name__ == "__main__":
    unittest.main()
