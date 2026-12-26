#!/usr/bin/env python3
"""Regression tests for required-job scope and exact-needs admission."""

from __future__ import annotations

import unittest

from hepta_blocking_ci_fanin import EXPECTED_JOBS, allowed_skipped, check

VALID_SCOPES = (
    ("false", "false", "false", "false"),
    ("false", "false", "false", "true"),
    ("true", "false", "false", "true"),
    ("true", "false", "true", "true"),
    ("true", "true", "true", "true"),
)


def needs_with_skips(skips: set[str]) -> dict[str, dict[str, str]]:
    return {
        name: {"result": "skipped" if name in skips else "success"}
        for name in EXPECTED_JOBS
    }


class BlockingCiFanInTests(unittest.TestCase):
    def test_valid_scope_combinations_accept_only_inapplicable_skips(self):
        for native, full, windows_wal, memory_federation in VALID_SCOPES:
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                allowed = allowed_skipped(native, full, windows_wal, memory_federation)
                self.assertNotIn("scope", allowed)
                self.assertNotIn("blob-size-policy", allowed)
                self.assertNotIn("codespell", allowed)
                check(
                    needs_with_skips(allowed),
                    native,
                    full,
                    windows_wal,
                    memory_federation,
                )

    def test_full_repository_changes_require_native_reverse_consumer_success(self):
        needs = needs_with_skips({"lightweight"})
        check(needs, "true", "true", "true", "true")
        needs["hepta-scoped"]["result"] = "skipped"
        with self.assertRaisesRegex(ValueError, "did not succeed"):
            check(needs, "true", "true", "true", "true")

    def test_native_scope_requires_worker_profile_qualification(self):
        self.assertIn("inference-worker-profile", EXPECTED_JOBS)
        for scope in VALID_SCOPES:
            if scope[0] != "true":
                continue
            allowed = allowed_skipped(*scope)
            self.assertNotIn("inference-worker-profile", allowed)
            check(needs_with_skips(allowed), *scope)
            for outcome in ("skipped", "failure", "cancelled"):
                needs = needs_with_skips(allowed)
                needs["inference-worker-profile"]["result"] = outcome
                with self.subTest(scope=scope, outcome=outcome):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, *scope)

    def test_static_scope_may_skip_worker_profile_but_not_fail_or_cancel_it(self):
        for scope in VALID_SCOPES:
            if scope[0] != "false":
                continue
            allowed = allowed_skipped(*scope)
            self.assertIn("inference-worker-profile", allowed)
            check(needs_with_skips(allowed), *scope)
            for outcome in ("failure", "cancelled"):
                needs = needs_with_skips(allowed)
                needs["inference-worker-profile"]["result"] = outcome
                with self.subTest(scope=scope, outcome=outcome):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, *scope)

    def test_missing_or_noncanonical_scope_is_never_static(self):
        for native, full, windows_wal, memory_federation in (
            (None, "false", "false", "true"),
            ("false", None, "false", "true"),
            ("", "false", "false", "true"),
            ("false", "", "false", "true"),
            ("TRUE", "false", "false", "true"),
            ("false", "False", "false", "true"),
            ("0", "false", "false", "true"),
            ("false", "1", "false", "true"),
            ("true", "false", None, "true"),
            ("true", "false", "", "true"),
            ("true", "false", "True", "true"),
            ("true", "false", "0", "true"),
        ):
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                with self.assertRaisesRegex(ValueError, "explicit lowercase"):
                    check(
                        needs_with_skips(set()),
                        native,
                        full,
                        windows_wal,
                        memory_federation,
                    )

    def test_full_repo_cannot_disable_native(self):
        with self.assertRaisesRegex(ValueError, "requires native"):
            check(needs_with_skips(set()), "false", "true", "true", "true")

    def test_windows_wal_scope_requires_native_and_full_repo_includes_it(self):
        with self.assertRaisesRegex(ValueError, "requires native"):
            check(needs_with_skips(set()), "false", "false", "true", "true")
        with self.assertRaisesRegex(ValueError, "requires windows_wal"):
            check(needs_with_skips(set()), "true", "true", "false", "true")

    def test_selected_wal_recovery_must_succeed(self):
        scope = ("true", "false", "true", "true")
        allowed = allowed_skipped(*scope)
        self.assertNotIn("windows-scope-wal", allowed)
        needs = needs_with_skips(allowed)
        check(needs, *scope)
        for outcome in ("skipped", "failure", "cancelled"):
            with self.subTest(outcome=outcome):
                needs["windows-scope-wal"]["result"] = outcome
                with self.assertRaisesRegex(ValueError, "did not succeed"):
                    check(needs, *scope)

    def test_selected_memory_federation_must_succeed_on_native_or_contract_docs(self):
        for scope in VALID_SCOPES:
            allowed = allowed_skipped(*scope)
            if scope[3] == "false":
                self.assertIn("memory-federation", allowed)
                check(needs_with_skips(allowed), *scope)
                continue
            self.assertNotIn("memory-federation", allowed)
            for outcome in ("skipped", "failure", "cancelled"):
                needs = needs_with_skips(allowed)
                needs["memory-federation"]["result"] = outcome
                with self.subTest(scope=scope, outcome=outcome):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, *scope)

    def test_memory_scope_cannot_be_missing_or_suppress_native_qualification(self):
        for value in (None, "", "TRUE", "0"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "explicit lowercase"):
                    check(needs_with_skips(set()), "false", "false", "false", value)
        with self.assertRaisesRegex(ValueError, "requires memory_federation"):
            check(needs_with_skips(set()), "true", "false", "false", "false")

    def test_missing_or_extra_required_job_rejected(self):
        for native, full, windows_wal, memory_federation in VALID_SCOPES:
            required = needs_with_skips(
                allowed_skipped(native, full, windows_wal, memory_federation)
            )
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                for job in EXPECTED_JOBS:
                    with self.subTest(removed=job):
                        reduced = dict(required)
                        del reduced[job]
                        with self.assertRaisesRegex(ValueError, "dependency set"):
                            check(reduced, native, full, windows_wal, memory_federation)
                expanded = dict(required)
                expanded["unreviewed-job"] = {"result": "success"}
                with self.assertRaisesRegex(ValueError, "dependency set"):
                    check(expanded, native, full, windows_wal, memory_federation)

    def test_skipping_applicable_job_is_rejected(self):
        for native, full, windows_wal, memory_federation in VALID_SCOPES:
            allowed = allowed_skipped(native, full, windows_wal, memory_federation)
            for job in EXPECTED_JOBS - allowed:
                with self.subTest(
                    native=native, full=full, windows_wal=windows_wal, skipped=job
                ):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(
                            needs_with_skips(allowed | {job}),
                            native,
                            full,
                            windows_wal,
                            memory_federation,
                        )

    def test_failure_and_cancellation_never_count_as_skipped(self):
        for outcome in ("failure", "cancelled"):
            for native, full, windows_wal, memory_federation in VALID_SCOPES:
                allowed = allowed_skipped(native, full, windows_wal, memory_federation)
                job = next(iter(sorted(allowed)))
                needs = needs_with_skips(allowed)
                needs[job]["result"] = outcome
                with self.subTest(
                    outcome=outcome, native=native, full=full, windows_wal=windows_wal
                ):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, native, full, windows_wal, memory_federation)


if __name__ == "__main__":
    unittest.main()
