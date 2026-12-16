#!/usr/bin/env python3
"""Regression tests for required-job scope and exact-needs admission."""

from __future__ import annotations

import unittest

from hepta_blocking_ci_fanin import EXPECTED_JOBS, allowed_skipped, check

VALID_SCOPES = (
    ("false", "false", "false"),
    ("true", "false", "false"),
    ("true", "false", "true"),
    ("true", "true", "true"),
)


def needs_with_skips(skips: set[str]) -> dict[str, dict[str, str]]:
    return {
        name: {"result": "skipped" if name in skips else "success"}
        for name in EXPECTED_JOBS
    }


class BlockingCiFanInTests(unittest.TestCase):
    def test_valid_scope_combinations_accept_only_inapplicable_skips(self):
        for native, full, windows_wal in VALID_SCOPES:
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                allowed = allowed_skipped(native, full, windows_wal)
                self.assertNotIn("scope", allowed)
                self.assertNotIn("blob-size-policy", allowed)
                self.assertNotIn("codespell", allowed)
                check(needs_with_skips(allowed), native, full, windows_wal)

    def test_full_repository_changes_require_native_reverse_consumer_success(self):
        needs = needs_with_skips({"lightweight"})
        check(needs, "true", "true", "true")
        needs["hepta-scoped"]["result"] = "skipped"
        with self.assertRaisesRegex(ValueError, "did not succeed"):
            check(needs, "true", "true", "true")

    def test_missing_or_noncanonical_scope_is_never_static(self):
        for native, full, windows_wal in (
            (None, "false", "false"),
            ("false", None, "false"),
            ("", "false", "false"),
            ("false", "", "false"),
            ("TRUE", "false", "false"),
            ("false", "False", "false"),
            ("0", "false", "false"),
            ("false", "1", "false"),
            ("true", "false", None),
            ("true", "false", ""),
            ("true", "false", "True"),
            ("true", "false", "0"),
        ):
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                with self.assertRaisesRegex(ValueError, "explicit lowercase"):
                    check(needs_with_skips(set()), native, full, windows_wal)

    def test_full_repo_cannot_disable_native(self):
        with self.assertRaisesRegex(ValueError, "requires native"):
            check(needs_with_skips(set()), "false", "true", "true")

    def test_windows_wal_scope_requires_native_and_full_repo_includes_it(self):
        with self.assertRaisesRegex(ValueError, "requires native"):
            check(needs_with_skips(set()), "false", "false", "true")
        with self.assertRaisesRegex(ValueError, "requires windows_wal"):
            check(needs_with_skips(set()), "true", "true", "false")

    def test_selected_wal_recovery_must_succeed(self):
        scope = ("true", "false", "true")
        allowed = allowed_skipped(*scope)
        self.assertNotIn("windows-scope-wal", allowed)
        needs = needs_with_skips(allowed)
        check(needs, *scope)
        for outcome in ("skipped", "failure", "cancelled"):
            with self.subTest(outcome=outcome):
                needs["windows-scope-wal"]["result"] = outcome
                with self.assertRaisesRegex(ValueError, "did not succeed"):
                    check(needs, *scope)

    def test_cognitive_schema_is_required_for_every_native_scope(self):
        for native, full, windows_wal in VALID_SCOPES:
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                allowed = allowed_skipped(native, full, windows_wal)
                if native == "false":
                    self.assertIn("cognitive-schema", allowed)
                    continue
                self.assertNotIn("cognitive-schema", allowed)
                needs = needs_with_skips(allowed)
                check(needs, native, full, windows_wal)
                for outcome in ("skipped", "failure", "cancelled"):
                    with self.subTest(outcome=outcome):
                        needs["cognitive-schema"]["result"] = outcome
                        with self.assertRaisesRegex(ValueError, "did not succeed"):
                            check(needs, native, full, windows_wal)

    def test_missing_or_extra_required_job_rejected(self):
        for native, full, windows_wal in VALID_SCOPES:
            required = needs_with_skips(allowed_skipped(native, full, windows_wal))
            with self.subTest(native=native, full=full, windows_wal=windows_wal):
                for job in EXPECTED_JOBS:
                    with self.subTest(removed=job):
                        reduced = dict(required)
                        del reduced[job]
                        with self.assertRaisesRegex(ValueError, "dependency set"):
                            check(reduced, native, full, windows_wal)
                expanded = dict(required)
                expanded["unreviewed-job"] = {"result": "success"}
                with self.assertRaisesRegex(ValueError, "dependency set"):
                    check(expanded, native, full, windows_wal)

    def test_skipping_applicable_job_is_rejected(self):
        for native, full, windows_wal in VALID_SCOPES:
            allowed = allowed_skipped(native, full, windows_wal)
            for job in EXPECTED_JOBS - allowed:
                with self.subTest(
                    native=native, full=full, windows_wal=windows_wal, skipped=job
                ):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(
                            needs_with_skips(allowed | {job}), native, full, windows_wal
                        )

    def test_failure_and_cancellation_never_count_as_skipped(self):
        for outcome in ("failure", "cancelled"):
            for native, full, windows_wal in VALID_SCOPES:
                allowed = allowed_skipped(native, full, windows_wal)
                job = next(iter(sorted(allowed)))
                needs = needs_with_skips(allowed)
                needs[job]["result"] = outcome
                with self.subTest(
                    outcome=outcome, native=native, full=full, windows_wal=windows_wal
                ):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, native, full, windows_wal)


if __name__ == "__main__":
    unittest.main()
