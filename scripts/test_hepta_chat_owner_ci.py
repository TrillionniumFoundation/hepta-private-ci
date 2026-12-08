"""Receipt rejection fixtures and the real required-gate consumer."""

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

from scripts.hepta_chat_owner_ci import passed_names, verify_result
from scripts.hepta_ci_scope import select


class PassedNamesTests(unittest.TestCase):
    def test_accepts_actual_nextest_capture_and_no_capture_lines(self):
        cases = (
            (
                "        PASS [   0.016s] (    1/20428) codex-agent-identity "
                "tests::agent_identity_jwks_url_uses_agent_identity_jwt_route",
                (
                    "codex-agent-identity",
                    "tests::agent_identity_jwks_url_uses_agent_identity_jwt_route",
                ),
            ),
            (
                "        PASS [   0.862s] codex-hepta-matrix-store::durable_core "
                "cursor_retention_tests::cursor_retention_preserves_gaps_and_deleted_tail_across_reopen",
                (
                    "codex-hepta-matrix-store::durable_core",
                    "cursor_retention_tests::cursor_retention_preserves_gaps_and_deleted_tail_across_reopen",
                ),
            ),
        )
        for line, expected in cases:
            for retry in (False, True):
                for ending in ("\n", "\r\n"):
                    with self.subTest(line=line, retry=retry, ending=ending):
                        sample = line.replace("PASS", "TRY 2 PASS") if retry else line
                        self.assertEqual(passed_names(sample + ending), {expected})
                        self.assertEqual(
                            passed_names("\x1b[32m" + sample + "\x1b[0m" + ending),
                            {expected},
                        )

    def test_ignores_incomplete_prefixed_and_nested_output(self):
        for counter in ("", "(1/1) "):
            line = f"PASS [0.001s] {counter}fixture-owner case"
            for sample in (
                "nested output: " + line,
                "test output: " + line,
                line + " unexpected-suffix",
                line.replace("fixture-owner case", "fixture-owner\ncase"),
                line.replace("[0.001s]", "[0.\n001s]"),
                "PASS [0.001s] (not-a-counter) fixture-owner case",
                "PASS [0.001s] (1/missing) fixture-owner case",
                "test case ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored;\n",
                "Summary [0.1s] 1 test run: 1 passed, 0 skipped\n",
            ):
                with self.subTest(sample=sample):
                    self.assertEqual(passed_names(sample), set())


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.output = Path(self.directory.name)
        self.command = ["just", "test", "--locked", "-p", "fixture-owner"]
        self.source = {
            "commit": "a" * 40,
            "tree": "b" * 40,
            "parents": ["c" * 40],
            "dirty": False,
        }
        self.required = frozenset({("fixture-owner", "case")})
        self.record = {
            "status": "passed",
            "exit_code": 0,
            "command_exit_code": 0,
            "timed_out": False,
            "output_limit_exceeded": False,
            "observed_failed_tests": 0,
            "observed_passed_tests": 1,
            "command": self.command.copy(),
            "before": copy.deepcopy(self.source),
            "after": copy.deepcopy(self.source),
            "tested_sha": self.source["commit"],
            "log_file": "fixture.log",
        }
        self.log = "        PASS [   0.001s] (1/1) fixture-owner case\nSummary [0.1s] 1 test run: 1 passed, 0 skipped\n"
        self.write_log(self.log)

    def write_log(self, text):
        (self.output / "fixture.log").write_text(text)
        self.record["log_sha256"] = hashlib.sha256(text.encode()).hexdigest()

    def verify(self, *, exact=True):
        verify_result(
            self.record,
            self.output,
            self.command,
            self.source,
            self.required,
            exact=exact,
        )

    def test_accepts_complete_bound_fixture_and_retry_pass_names(self):
        self.verify()
        self.assertEqual(
            passed_names(self.log.replace("PASS", "TRY 2 PASS")), set(self.required)
        )

    def test_accepts_no_capture_with_nested_libtest_counted_once(self):
        self.write_log(
            "running 1 test\ntest case ... ok\n"
            "test result: ok. 1 passed; 0 failed; 0 ignored;\n"
            + self.log.replace("(1/1) ", "")
        )
        self.verify()

    def test_package_and_case_names_remain_exact_in_both_formats(self):
        for counter in ("", "(1/1) "):
            for names in (
                "fixture-owner-other case",
                "fixture-owner case_other",
                "fixture-owner other_case",
                "fixture-owner::other-binary case",
            ):
                with self.subTest(counter=counter, names=names):
                    self.write_log(
                        f"PASS [0.001s] {counter}{names}\n"
                        "Summary [0.1s] 1 test run: 1 passed, 0 skipped\n"
                    )
                    with self.assertRaises(ValueError):
                        self.verify()

    def test_nested_success_cannot_replace_required_runner_pass(self):
        self.write_log(
            "test case ... ok\n"
            "test result: ok. 1 passed; 0 failed; 0 ignored;\n"
            "Summary [0.1s] 1 test run: 1 passed, 0 skipped\n"
        )
        with self.assertRaises(ValueError):
            self.verify()

    def test_terminal_runner_failure_overrides_nested_success(self):
        for nested in (
            "test result: ok. 1 passed; 0 failed; 0 ignored;\n",
            "Summary [0.001s] 1 test run: 1 passed, 0 skipped\n",
        ):
            with self.subTest(nested=nested):
                self.write_log(
                    nested
                    + self.log.replace("(1/1) ", "")
                    + "Summary [0.2s] 2 tests run: 1 passed, 1 timed out, 0 skipped\n"
                )
                with self.assertRaises(ValueError):
                    self.verify()

    def test_rejects_every_nonpassing_execution_state(self):
        for key, value in (
            ("status", "running"),
            ("exit_code", 100),
            ("command_exit_code", None),
            ("timed_out", True),
            ("output_limit_exceeded", True),
            ("observed_failed_tests", 1),
            ("command", ["true"]),
            ("tested_sha", "d" * 40),
        ):
            with self.subTest(field=key):
                previous = self.record[key]
                self.record[key] = value
                with self.assertRaises(ValueError):
                    self.verify()
                self.record[key] = previous

    def test_rejects_tree_or_parent_changes_and_dirty_source(self):
        for field, replacement in (
            ("tree", "d" * 40),
            ("parents", []),
            ("dirty", True),
        ):
            with self.subTest(field=field):
                original = self.record["after"][field]
                self.record["after"][field] = replacement
                with self.assertRaises(ValueError):
                    self.verify()
                self.record["after"][field] = original

    def test_rejects_tampered_log_even_with_success_receipt(self):
        (self.output / "fixture.log").write_text("changed")
        with self.assertRaises(ValueError):
            self.verify()

    def test_rejects_missing_case_even_when_aggregate_count_matches(self):
        self.write_log(self.log.replace("fixture-owner case", "fixture-owner other"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_rejects_zero_or_fabricated_summary_counts(self):
        self.write_log(self.log.replace("1 passed", "0 passed"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_rejects_internal_fixture_skip_reported_as_runner_pass(self):
        self.write_log("skipping missing native fixture\n" + self.log)
        with self.assertRaises(ValueError):
            self.verify()

    def test_rejects_unexpected_queue_case_but_full_packages_can_have_more(self):
        self.write_log(
            "PASS [0.001s] (2/2) fixture-owner other\n"
            + self.log.replace("1 test run: 1 passed", "2 tests run: 2 passed")
        )
        self.record["observed_passed_tests"] = 2
        with self.assertRaises(ValueError):
            self.verify()
        self.verify(exact=False)

    def test_rejects_log_path_escape_and_symlink(self):
        for value in ("../fixture.log", "/tmp/fixture.log", ""):
            self.record["log_file"] = value
            with self.subTest(path=value), self.assertRaises(ValueError):
                self.verify()
        self.record["log_file"] = "alias.log"
        (self.output / "alias.log").symlink_to(self.output / "fixture.log")
        with self.assertRaises(ValueError):
            self.verify()


class RequiredGateTests(unittest.TestCase):
    def test_owner_dependencies_and_shared_build_inputs_select_chat(self):
        for path in (
            "codex-rs/hepta-matrixd/src/chat.rs",
            "codex-rs/hepta-matrix-store/src/dispatch.rs",
            "codex-rs/hepta-agentd/src/client.rs",
            "codex-rs/ext/queue/src/lib.rs",
            "codex-rs/app-server-client/src/lib.rs",
            "codex-rs/app-server-protocol/src/lib.rs",
            "codex-rs/core/src/codex.rs",
            "codex-rs/state/src/lib.rs",
            "codex-rs/protocol/src/lib.rs",
            "apps/hepta-ui-shared/chat_transport.rs",
            "apps/hepta-control-ui/rust/core/tests/chat_transport.rs",
            "scripts/hepta_chat_owner_ci.py",
            "scripts/test_hepta_chat_owner_ci.py",
            "codex-rs/Cargo.lock",
            ".github/workflows/hepta-chat-owner-qualification.yml",
        ):
            with self.subTest(path=path):
                self.assertTrue(select([path])["chat_owner"])
        self.assertFalse(select(["README.md"])["chat_owner"])
        self.assertTrue(select([], force_full=True)["chat_owner"])

    def test_actual_required_consumer_rejects_selected_skipped_chat_job(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/blocking-ci.yml").read_text()
        block = workflow.split("  required:\n", 1)[1]
        self.assertIn("      - hepta-chat-owner\n", block)
        dependencies = re.findall(
            r"^\s+- ([a-z][a-z0-9-]*)$", block.split("    runs-on:", 1)[0], re.M
        )
        inline = re.search(r"python3 - <<'PY'\n(.*?)\n\s*PY\n", block, re.S)[1]
        for selected in ("true", "false", "", "unknown"):
            env = dict(os.environ)
            env.update({key.upper(): "false" for key in select([])})
            env["CHAT_OWNER"] = selected
            policy = subprocess.run(
                [sys.executable, "-c", textwrap.dedent(inline)],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if selected not in {"true", "false"}:
                self.assertNotEqual(policy.returncode, 0)
                continue
            self.assertEqual(policy.returncode, 0, policy.stderr)
            allowed = policy.stdout.strip()
            env.update(
                NEEDS=json.dumps(
                    {
                        name: {
                            "result": "skipped"
                            if name == "hepta-chat-owner"
                            else "success"
                        }
                        for name in dependencies
                    }
                ),
                EXPECTED_NEEDS=json.dumps(dependencies),
                ALLOWED_SKIPPED=allowed,
            )
            result = subprocess.run(
                [sys.executable, str(root / ".github/scripts/check_ci_results.py")],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(result.returncode == 0, selected == "false", result.stdout)


if __name__ == "__main__":
    unittest.main()
