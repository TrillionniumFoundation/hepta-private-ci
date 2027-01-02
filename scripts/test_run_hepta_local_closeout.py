"""Test that the local acceptance runner cannot manufacture a closure claim."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import run_hepta_local_closeout as mod


class LocalCloseoutTests(unittest.TestCase):
    def test_unmounted_checkout_is_not_a_source(self):
        with tempfile.TemporaryDirectory() as root:
            result = mod.git_snapshot(Path(root) / "not-mount")
            self.assertFalse(result["usable"])
            self.assertNotIn("commit", result)

    def test_real_local_git_source_identity(self):
        with tempfile.TemporaryDirectory() as root:
            src = Path(root)
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-q",
                    "--allow-empty",
                    "-m",
                    "baseline",
                ],
                check=True,
            )
            result = mod.git_snapshot(src)
            self.assertTrue(result["usable"])
            self.assertEqual(len(result["commit"]), 40)
            self.assertEqual(len(result["tree"]), 40)
            self.assertTrue(result["clean"])
            (src / "untracked").write_text("x")
            self.assertFalse(mod.git_snapshot(src)["clean"])

    def test_inactive_git_filter_does_not_block_clean_source(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            src = base / "checkout"
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            (src / "plain.txt").write_text("no filters\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(src), "add", "plain.txt"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-q",
                    "-m",
                    "baseline",
                ],
                check=True,
            )
            # Ubuntu Actions provides filter.lfs globally. Without matching
            # tracked attributes, this harmless registration is not executable
            # by git status and must not block normal local source checks.
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "config",
                    "filter.lfs.clean",
                    "unused-git-lfs-clean-driver",
                ],
                check=True,
            )
            result = mod.git_snapshot(src)
            self.assertTrue(result["usable"], result)
            self.assertTrue(result["clean"], result)

    @unittest.skipUnless(os.name == "posix", "POSIX executable Git config fixture")
    def test_git_fsmonitor_cannot_execute_during_source_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            src = base / "checkout"
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-q",
                    "--allow-empty",
                    "-m",
                    "baseline",
                ],
                check=True,
            )
            probe = base / "hook-executed"
            hook = base / "fsmonitor.sh"
            hook.write_text(
                '#!/bin/sh\nprintf x >> "' + str(probe) + '"\nprintf "\n"\n',
                encoding="utf-8",
            )
            hook.chmod(0o700)
            subprocess.run(
                ["git", "-C", str(src), "config", "core.fsmonitor", str(hook)],
                check=True,
            )

            proof = mod.git_snapshot(src)
            self.assertFalse(proof["usable"])
            self.assertEqual(proof["reason"], "unreviewed executable Git configuration")
            self.assertEqual(proof["blocked_git_config_keys"], ["core.fsmonitor"])
            self.assertFalse(
                probe.exists(), "source preflight executed an unreviewed Git hook"
            )

    @unittest.skipUnless(os.name == "posix", "POSIX executable Git config fixture")
    def test_git_clean_filter_cannot_execute_during_source_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            src = base / "checkout"
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            source = src / "content.txt"
            source.write_text("original\n", encoding="utf-8")
            (src / ".gitattributes").write_text(
                "content.txt filter=exec\n", encoding="utf-8"
            )
            subprocess.run(["git", "-C", str(src), "add", "."], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-q",
                    "-m",
                    "baseline",
                ],
                check=True,
            )
            probe = base / "filter-executed"
            driver = base / "filter.sh"
            driver.write_text(
                '#!/bin/sh\nprintf x >> "' + str(probe) + '"\ncat\n', encoding="utf-8"
            )
            driver.chmod(0o700)
            subprocess.run(
                ["git", "-C", str(src), "config", "filter.exec.clean", str(driver)],
                check=True,
            )
            # Even an unchanged file can trigger a clean filter when Git
            # refreshes metadata. The marker is outside the tracked tree.
            modified = source.stat().st_mtime_ns + 3_000_000_000
            os.utime(source, ns=(modified, modified))

            proof = mod.git_snapshot(src)
            self.assertFalse(proof["usable"])
            self.assertEqual(proof["blocked_git_config_keys"], ["filter.exec.clean"])
            self.assertFalse(
                probe.exists(), "source preflight executed an unreviewed filter"
            )

    def test_linked_worktree_is_a_supported_exact_source(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            original = base / "original"
            sibling = base / "sibling"
            subprocess.run(["git", "init", "-q", str(original)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(original),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-q",
                    "--allow-empty",
                    "-m",
                    "baseline",
                ],
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(original),
                    "worktree",
                    "add",
                    "-qb",
                    "test-sibling",
                    str(sibling),
                ],
                check=True,
            )
            self.assertTrue((sibling / ".git").is_file())
            snap = mod.git_snapshot(sibling)
            self.assertTrue(snap["usable"])
            self.assertTrue(snap["clean"])
            self.assertEqual(snap["tree"], mod.git_snapshot(original)["tree"])

    def test_subdirectory_cannot_impersonate_repository_root(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            subprocess.run(["git", "init", "-q", str(base)], check=True)
            (base / "nested").mkdir()
            self.assertFalse(mod.git_snapshot(base / "nested")["usable"])

    def test_p3_checks_moved_pure_contract_not_removed_adapter_file(self):
        required = mod.STAGES["P3"]["required"]
        self.assertIn(
            ("hepta", "codex-rs/hepta-types/src/execution_contract.rs"), required
        )
        self.assertNotIn(
            ("hepta", "codex-rs/hepta-codex-adapter/src/execution_contract.rs"),
            required,
        )

    def test_dirty_repository_blocks_exact_source_checks_even_if_mocked_green(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            roots = {"hepta": base / "hepta", "runtime": base / "runtime"}
            for path in roots.values():
                path.mkdir()
                subprocess.run(["git", "init", "-q", str(path)], check=True)
            for stage in mod.STAGES.values():
                for repo, rel in stage["required"]:
                    file = roots[repo] / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.touch()
            for path in roots.values():
                subprocess.run(["git", "-C", str(path), "add", "."], check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(path),
                        "-c",
                        "user.name=LocalTest",
                        "-c",
                        "user.email=local@example.invalid",
                        "commit",
                        "-qm",
                        "baseline",
                    ],
                    check=True,
                )
            (roots["hepta"] / "untracked-src").write_text("uncommitted bytes")
            with (
                patch.object(
                    mod, "run_check", return_value={"status": "PASS_LOCAL"}
                ) as mocked,
                patch.object(
                    sys,
                    "argv",
                    [
                        "run",
                        "--hepta",
                        str(roots["hepta"]),
                        "--runtime",
                        str(roots["runtime"]),
                        "--report-dir",
                        str(base / "results"),
                        "--execute-checks",
                    ],
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = mod.main()
            self.assertEqual(code, 2)
            self.assertEqual(mocked.call_count, 0)
            report = json.loads(
                next((base / "results").glob("run-*/acceptance.json")).read_text()
            )
            self.assertTrue(
                all(
                    s["status"] == "BLOCKED_DIRTY_WORKTREE"
                    for s in report["stages"].values()
                )
            )

    def test_p6_exact_head_workflow_includes_contract_and_native_owner_triggers(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github/workflows/hepta-p6-codex-native-parity.yml"
        )
        self.assertTrue(workflow.is_file())
        source = workflow.read_text(encoding="utf-8")
        for path in (
            "qa/meta-network-scale/p6_fallback_gate.py",
            "scripts/run_hepta_local_closeout.py",
            "codex-rs/hepta-types/src/execution_contract.rs",
            "codex-rs/hepta-codex-adapter/src/**",
            "codex-rs/hepta-operations/src/**",
            "codex-rs/hepta-agentd/src/**",
        ):
            with self.subTest(path=path):
                self.assertIn(path, source)
        self.assertIn("github.event.pull_request.head.sha || github.sha", source)
        self.assertIn('test "$(git rev-parse HEAD)" = "$EXPECTED_SHA"', source)
        self.assertIn("persist-credentials: false", source)
        self.assertIn("git status --porcelain=v1 --untracked-files=all", source)
        self.assertNotIn("production_qualified: true", source)

    def test_absent_binary_fail_closed(self):
        with tempfile.TemporaryDirectory() as root:
            r = mod.run_check(
                ["nonexistent-hepta-executor-check-binary-000", "--version"],
                Path(root),
                10,
                Path(root) / "log",
            )
            self.assertEqual(r["status"], "BLOCKED_TOOL_MISSING")

    def test_passing_check_produces_nonworldwritable_provenance_log(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "test.log"
            r = mod.run_check(
                [sys.executable, "-c", "print('test-only')"], Path(root), 10, p
            )
            self.assertEqual(r["status"], "PASS_LOCAL")
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            self.assertIn("test-only", p.read_text())
            self.assertEqual(len(r["log_sha256"]), 64)

    def test_failing_check_not_relabelled(self):
        with tempfile.TemporaryDirectory() as root:
            r = mod.run_check(
                [sys.executable, "-c", "raise SystemExit(7)"],
                Path(root),
                10,
                Path(root) / "f.log",
            )
            self.assertEqual(r["status"], "FAIL_LOCAL")
            self.assertEqual(r["exit_code"], 7)

    def test_timed_out_check_stays_blocked(self):
        with tempfile.TemporaryDirectory() as root:
            r = mod.run_check(
                [sys.executable, "-c", "import time; time.sleep(3)"],
                Path(root),
                1,
                Path(root) / "x.log",
            )
            self.assertEqual(r["status"], "BLOCKED_TIMEOUT")

    def test_missing_repositories_report_every_stage_blocked(self):
        with tempfile.TemporaryDirectory() as root:
            report_path = Path(root) / "results"
            args = [
                "run",
                "--hepta",
                str(Path(root) / "missing1"),
                "--runtime",
                str(Path(root) / "missing2"),
                "--report-dir",
                str(report_path),
            ]
            with (
                patch.object(sys, "argv", args),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = mod.main()
            self.assertEqual(code, 2)
            reports = list(report_path.glob("run-*/acceptance.json"))
            self.assertEqual(len(reports), 1)
            data = json.loads(reports[0].read_text())
            self.assertFalse(data["production_qualified"])
            self.assertEqual(set(data["stages"]), set(mod.STAGES))
            self.assertTrue(
                all(s["status"].startswith("BLOCKED") for s in data["stages"].values())
            )

    def test_mounted_clean_sources_but_not_run_are_still_blocked(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            roots = {"hepta": base / "hepta", "runtime": base / "runtime"}
            for name, path in roots.items():
                path.mkdir()
                subprocess.run(["git", "init", "-q", str(path)], check=True)
            for stage in mod.STAGES.values():
                for repo, rel in stage["required"]:
                    file = roots[repo] / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.touch()
            for name, path in roots.items():
                subprocess.run(["git", "-C", str(path), "add", "."], check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(path),
                        "-c",
                        "user.name=LocalTest",
                        "-c",
                        "user.email=local@example.invalid",
                        "commit",
                        "-q",
                        "--allow-empty",
                        "-m",
                        "test",
                    ],
                    check=True,
                )
            with (
                patch.object(
                    sys,
                    "argv",
                    [
                        "run",
                        "--hepta",
                        str(roots["hepta"]),
                        "--runtime",
                        str(roots["runtime"]),
                        "--report-dir",
                        str(base / "results"),
                    ],
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = mod.main()
            self.assertEqual(code, 2)
            report = json.loads(
                next((base / "results").glob("run-*/acceptance.json")).read_text()
            )
            self.assertTrue(
                all(s["status"] == "BLOCKED_NOT_RUN" for s in report["stages"].values())
            )
            self.assertFalse(report["production_qualified"])

    def test_source_mutation_during_green_tests_never_reports_exact_source(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            roots = {"hepta": base / "hepta", "runtime": base / "runtime"}
            for path in roots.values():
                path.mkdir()
                subprocess.run(["git", "init", "-q", str(path)], check=True)
            for stage in mod.STAGES.values():
                for repo, rel in stage["required"]:
                    file = roots[repo] / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text("baseline")
            for path in roots.values():
                subprocess.run(["git", "-C", str(path), "add", "."], check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(path),
                        "-c",
                        "user.name=LocalTest",
                        "-c",
                        "user.email=local@example.invalid",
                        "commit",
                        "-qm",
                        "baseline",
                    ],
                    check=True,
                )

            def claims_pass_but_changes_source(*args, **kwargs):
                (roots["hepta"] / "uncommitted-during-test").write_text("mutation")
                return {"status": "PASS_LOCAL"}

            with (
                patch.object(
                    mod, "run_check", side_effect=claims_pass_but_changes_source
                ),
                patch.object(
                    sys,
                    "argv",
                    [
                        "run",
                        "--hepta",
                        str(roots["hepta"]),
                        "--runtime",
                        str(roots["runtime"]),
                        "--report-dir",
                        str(base / "results"),
                        "--execute-checks",
                    ],
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = mod.main()
            self.assertEqual(code, 2)
            report = json.loads(
                next((base / "results").glob("run-*/acceptance.json")).read_text()
            )
            self.assertEqual(
                report["stages"]["P0"]["status"], "BLOCKED_SOURCE_CHANGED_DURING_CHECKS"
            )
            self.assertFalse(report["production_qualified"])

    def test_all_local_checks_cannot_claim_full_acceptance(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            roots = {"hepta": base / "hepta", "runtime": base / "runtime"}
            for path in roots.values():
                path.mkdir()
                subprocess.run(["git", "init", "-q", str(path)], check=True)
            for stage in mod.STAGES.values():
                for repo, rel in stage["required"]:
                    file = roots[repo] / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.touch()
            for path in roots.values():
                subprocess.run(["git", "-C", str(path), "add", "."], check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(path),
                        "-c",
                        "user.name=LocalTest",
                        "-c",
                        "user.email=local@example.invalid",
                        "commit",
                        "-q",
                        "--allow-empty",
                        "-m",
                        "test",
                    ],
                    check=True,
                )
            with (
                patch.object(mod, "run_check", return_value={"status": "PASS_LOCAL"}),
                patch.object(
                    sys,
                    "argv",
                    [
                        "run",
                        "--hepta",
                        str(roots["hepta"]),
                        "--runtime",
                        str(roots["runtime"]),
                        "--report-dir",
                        str(base / "results"),
                        "--execute-checks",
                    ],
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = mod.main()
            self.assertEqual(
                code,
                3,
                "passing local checks must never give a green production exit code",
            )
            report = json.loads(
                next((base / "results").glob("run-*/acceptance.json")).read_text()
            )
            self.assertFalse(report["production_qualified"])
            self.assertTrue(
                all(
                    x["status"] == "SOURCE_TESTED_EXTERNAL_EVIDENCE_PENDING"
                    for x in report["stages"].values()
                )
            )

    def setUp(self):
        # The hosted Python setup action injects two loader/build paths into
        # this *test process*. Model a clean local runner without deleting the
        # paths required to launch CPython subprocess fixtures. Production
        # unreviewed_environment_keys() still rejects these overrides.
        bootstrap_paths = {
            key: os.environ[key]
            for key in ("LD_LIBRARY_PATH", "PKG_CONFIG_PATH")
            if os.environ.get(key)
        }
        verifier = mod.unreviewed_environment_keys

        def fixture_environment(environment=None):
            names = verifier(environment)
            if environment is not None:
                return names
            return [
                name
                for name in names
                if name not in bootstrap_paths
                or os.environ.get(name) != bootstrap_paths[name]
            ]

        guard = patch.object(
            mod, "unreviewed_environment_keys", side_effect=fixture_environment
        )
        guard.start()
        self.addCleanup(guard.stop)

    @unittest.skipUnless(os.name == "posix", "POSIX executable hooks fixture")
    def test_clean_source_refuses_executable_default_git_hook(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            src = base / "checkout"
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            (src / "source.rs").write_text("pub fn source() {}\n")
            subprocess.run(["git", "-C", str(src), "add", "source.rs"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-qm",
                    "base",
                ],
                check=True,
            )
            hooks = src / ".git" / "hooks"
            script = hooks / "pre-commit"
            marker = base / "hook-invoked"
            script.write_text(
                '#!/bin/sh\nprintf ran > "' + str(marker) + '"\n',
                encoding="utf-8",
            )
            script.chmod(0o700)
            self.assertEqual(
                subprocess.run(
                    ["git", "-C", str(src), "status", "--porcelain=v1"],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip(),
                "",
            )
            proof = mod.git_snapshot(src)
            self.assertFalse(proof["usable"], proof)
            self.assertEqual(proof["reason"], "unreviewed executable Git hooks")
            self.assertEqual(proof["blocked_git_hook_names"], ["pre-commit"])
            self.assertFalse(marker.exists(), "source preflight ran a Git hook")
            script.rename(hooks / "pre-commit.sample")
            self.assertTrue(mod.git_snapshot(src)["usable"])

    @unittest.skipUnless(os.name == "posix", "POSIX executable hooks fixture")
    def test_custom_hooks_path_and_linked_hooks_directory_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            src = base / "checkout"
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "--allow-empty",
                    "-qm",
                    "baseline",
                ],
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(src),
                    "config",
                    "core.hooksPath",
                    str(base / "outside-hooks"),
                ],
                check=True,
            )
            proof = mod.git_snapshot(src)
            self.assertFalse(proof["usable"])
            self.assertEqual(proof["reason"], "unreviewed executable Git hooks path")
            subprocess.run(
                ["git", "-C", str(src), "config", "--unset", "core.hooksPath"],
                check=True,
            )
            hook_dir = src / ".git" / "hooks"
            hook_dir.rename(src / ".git" / "hooks-original")
            hook_dir.symlink_to(base, target_is_directory=True)
            proof = mod.git_snapshot(src)
            self.assertFalse(proof["usable"])
            self.assertEqual(proof["reason"], "unreviewed executable Git hooks path")

    def test_missing_local_git_binary_fails_closed(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(mod.subprocess, "run", side_effect=FileNotFoundError()),
        ):
            proof = mod.git_snapshot(Path(root))
            self.assertFalse(proof["usable"])
            self.assertEqual(proof["reason"], "FileNotFoundError")

    def test_bounded_cargo_log_flood_kills_child_and_records_digest(self):
        with tempfile.TemporaryDirectory() as root:
            location = Path(root) / "flood.log"
            code = "import os\nchunk = b'x' * 65536\nwhile True: os.write(1, chunk)\n"
            with patch.object(mod, "MAX_CHECK_LOG_BYTES", 128 * 1024):
                receipt = mod.run_check(
                    [sys.executable, "-c", code], Path(root), 5, location
                )
            self.assertEqual(receipt["status"], "BLOCKED_OUTPUT_LIMIT")
            self.assertLessEqual(location.stat().st_size, 128 * 1024 + 64)
            self.assertEqual(location.stat().st_mode & 0o777, 0o600)
            import hashlib

            self.assertEqual(
                receipt["log_sha256"], hashlib.sha256(location.read_bytes()).hexdigest()
            )

    def test_posix_kernel_log_cap_is_enforced_before_parent_poll(self):
        if os.name != "posix":
            self.skipTest("POSIX RLIMIT_FSIZE only")
        with tempfile.TemporaryDirectory() as root:
            marker = Path(root) / "kernel-limit-observed"
            source = (
                "import os, signal, errno\n"
                "from pathlib import Path\n"
                "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
                "try:\n"
                "    while True: os.write(1, b'x' * 16384)\n"
                "except OSError as error:\n"
                f"    Path({str(marker)!r}).write_text(str(error.errno))\n"
            )
            with (
                patch.object(mod, "MAX_CHECK_LOG_BYTES", 128 * 1024),
                patch.object(mod, "CHECK_POLL_SECONDS", 0.5),
            ):
                receipt = mod.run_check(
                    [sys.executable, "-c", source],
                    Path(root),
                    5,
                    Path(root) / "kernel-fsize.log",
                )
            self.assertEqual(receipt["status"], "BLOCKED_OUTPUT_LIMIT")
            self.assertEqual(marker.read_text(), "27")  # errno.EFBIG
            self.assertLessEqual(
                (Path(root) / "kernel-fsize.log").stat().st_size, 128 * 1024 + 80
            )

    def test_nonposix_without_job_object_cannot_execute_local_gate(self):
        # A launcher can exit zero while its descendants continue running on
        # Windows. Refuse to certify that as a completed local gate until the
        # execution owner has a whole-process-tree kill/reap primitive.
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(mod, "_has_isolated_process_groups", return_value=False),
            patch.object(mod.subprocess, "Popen") as spawned,
        ):
            location = Path(root) / "no-unfenced-windows-check.log"
            receipt = mod.run_check(
                [sys.executable, "-c", "print('fake pass')"],
                Path(root),
                5,
                location,
            )
            self.assertEqual(receipt["status"], "BLOCKED_PROCESS_ISOLATION_UNAVAILABLE")
            self.assertFalse(location.exists())
            spawned.assert_not_called()

    def test_successful_wrapper_with_live_descendant_is_not_a_success(self):
        if os.name != "posix":
            self.skipTest("POSIX process groups required")
        with tempfile.TemporaryDirectory() as root:
            code = (
                "import subprocess, sys\n"
                "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'], "
                "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, "
                "stderr=subprocess.DEVNULL)\n"
                "print('wrapper exited')\n"
            )
            result = mod.run_check(
                [sys.executable, "-c", code],
                Path(root),
                5,
                Path(root) / "descendant.log",
            )
            self.assertEqual(result["status"], "BLOCKED_DESCENDANTS")

    def test_unreviewed_execution_env_is_rejected_without_disclosing_values(self):
        cases = {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.worktree",
            "RUSTFLAGS": "--cfg=unreviewed",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "/tmp/fake-linker",
            "RUSTC_WRAPPER": "/tmp/fake-rustc-wrapper",
            "LD_PRELOAD": "/tmp/fake.so",
            "PYTHONPATH": "/tmp/fake-python-tests",
            "CARGO_HOME": "/tmp/fake-cargo-config",
        }
        for name, value in cases.items():
            with self.subTest(variable=name):
                self.assertEqual(mod.unreviewed_environment_keys({name: value}), [name])
        self.assertEqual(
            mod.unreviewed_environment_keys(
                {
                    "RUST_BACKTRACE": "full",
                    "RUST_LOG": "warn",
                    "CARGO_TERM_COLOR": "always",
                }
            ),
            [],
        )

    def test_env_poisoning_blocks_git_source_identity_before_subprocess(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(mod.os.environ, {"GIT_CONFIG_COUNT": "1"}),
            patch.object(mod.subprocess, "run") as invoked,
        ):
            proof = mod.git_snapshot(Path(root))
            self.assertFalse(proof["usable"])
            self.assertEqual(proof["reason"], "unreviewed local execution environment")
            self.assertIn("GIT_CONFIG_COUNT", proof["blocked_environment_keys"])
            self.assertNotIn("1", proof["blocked_environment_keys"])
            invoked.assert_not_called()

    def test_changed_loader_path_cannot_reuse_fixture_baseline(self):
        with patch.dict(mod.os.environ, {"LD_LIBRARY_PATH": "/tmp/unreviewed-loader"}):
            self.assertIn("LD_LIBRARY_PATH", mod.unreviewed_environment_keys())

    def test_env_poisoning_blocks_checks_without_executing_any_binary(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(mod.os.environ, {"RUSTFLAGS": "--cfg=unreviewed"}),
            patch.object(mod.subprocess, "Popen") as invoked,
        ):
            location = Path(root) / "no-binary-executed.log"
            result = mod.run_check(
                [sys.executable, "-c", "print('fake green')"], Path(root), 5, location
            )
            self.assertEqual(result["status"], "BLOCKED_UNREVIEWED_ENVIRONMENT")
            self.assertEqual(result["blocked_environment_keys"], ["RUSTFLAGS"])
            self.assertFalse(location.exists())
            invoked.assert_not_called()

    def test_local_git_replace_ref_cannot_launder_uncommitted_source(self):
        # A local replace ref is not visible in porcelain status. Without
        # --no-replace-objects, cat-file returns a substituted blob from HEAD.
        with tempfile.TemporaryDirectory() as root:
            source = Path(root)
            target = source / "tracked.rs"
            subprocess.run(["git", "init", "-q", str(source)], check=True)
            target.write_bytes(b"frozen original\\n")
            subprocess.run(["git", "-C", str(source), "add", "tracked.rs"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-qm",
                    "baseline",
                ],
                check=True,
            )
            old_oid = subprocess.run(
                ["git", "-C", str(source), "rev-parse", "HEAD:tracked.rs"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            malicious = b"unreviewed replacement\\n"
            new_oid = (
                subprocess.run(
                    ["git", "-C", str(source), "hash-object", "-w", "--stdin"],
                    input=malicious,
                    check=True,
                    capture_output=True,
                )
                .stdout.decode()
                .strip()
            )
            subprocess.run(
                ["git", "-C", str(source), "replace", old_oid, new_oid], check=True
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "update-index",
                    "--assume-unchanged",
                    "tracked.rs",
                ],
                check=True,
            )
            target.write_bytes(malicious)
            self.assertEqual(
                subprocess.run(
                    ["git", "-C", str(source), "status", "--porcelain=v1"],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip(),
                "",
            )
            # The vulnerable command would accept the altered bytes as HEAD.
            substituted = subprocess.run(
                ["git", "-C", str(source), "cat-file", "blob", old_oid],
                check=True,
                capture_output=True,
            ).stdout
            self.assertEqual(substituted, malicious)
            proof = mod.git_snapshot(source)
            self.assertFalse(proof["usable"], proof)
            self.assertEqual(proof["reason"], "unreviewed Git object replacement refs")
            self.assertFalse(mod.committed_regular_file(source, "tracked.rs"))

    def test_required_source_must_be_exact_tracked_regular_head_bytes(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root)
            subprocess.run(["git", "init", "-q", str(source)], check=True)
            (source / ".gitignore").write_text("ignored.rs\n")
            (source / "tracked.rs").write_bytes(b"committed bytes\n")
            (source / "ignored.rs").write_bytes(b"untracked ignored payload")
            (source / "symlink.rs").symlink_to(source / "tracked.rs")
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "add",
                    ".gitignore",
                    "tracked.rs",
                    "symlink.rs",
                ],
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-qm",
                    "baseline",
                ],
                check=True,
            )
            self.assertTrue(mod.git_snapshot(source)["clean"])
            self.assertTrue(mod.committed_regular_file(source, "tracked.rs"))
            self.assertFalse(mod.committed_regular_file(source, "ignored.rs"))
            self.assertFalse(mod.committed_regular_file(source, "symlink.rs"))
            # Git can intentionally hide dirty bytes from porcelain status.
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "update-index",
                    "--assume-unchanged",
                    "tracked.rs",
                ],
                check=True,
            )
            (source / "tracked.rs").write_bytes(b"tampered after HEAD")
            self.assertTrue(mod.git_snapshot(source)["clean"])
            self.assertFalse(mod.committed_regular_file(source, "tracked.rs"))

    def test_output_cap_includes_terminal_blocker_receipt(self):
        # A child hitting RLIMIT_FSIZE fills the log to the exact budget.
        # The refusal marker must not grow the finalized file beyond that cap.
        with tempfile.TemporaryDirectory() as root:
            log_path = Path(root) / "bounded.log"
            cap = 4096
            with patch.object(mod, "MAX_CHECK_LOG_BYTES", cap):
                result = mod.run_check(
                    [
                        sys.executable,
                        "-c",
                        "import sys; sys.stdout.write('x' * 262144); sys.stdout.flush()",
                    ],
                    Path(root),
                    10,
                    log_path,
                )
            self.assertEqual(result["status"], "BLOCKED_OUTPUT_LIMIT", result)
            data = log_path.read_bytes()
            self.assertLessEqual(len(data), cap)
            self.assertTrue(
                data.endswith(b"\nHEPTA_LOCAL_GATE: BLOCKED_OUTPUT_LIMIT\n"),
                "the denial trailer must survive truncation",
            )

    def test_tracked_regular_file_is_pinned(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "module.rs").write_text("fn main() {}", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "module.rs"], check=True)
            result = mod.required_file_pin(repo, "module.rs")
            self.assertTrue(result["present"])
            self.assertTrue(result["pinned"])
            self.assertEqual(result["reason"], "TRACKED_REGULAR_FILE")

    def test_clean_git_worktree_with_external_symlink_is_not_pinned(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            repo = base / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            external = base / "unreviewed.rs"
            external.write_text("unreviewed contents", encoding="utf-8")
            (repo / "module.rs").symlink_to(external)
            subprocess.run(["git", "-C", str(repo), "add", "module.rs"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-qm",
                    "tracked symlink",
                ],
                check=True,
            )
            self.assertTrue(mod.git_snapshot(repo)["clean"])
            result = mod.required_file_pin(repo, "module.rs")
            self.assertTrue(result["present"])
            self.assertFalse(result["pinned"])
            self.assertEqual(result["reason"], "SYMLINKED_SOURCE_PATH")

    def test_clean_worktree_with_ignored_untracked_required_file_is_not_pinned(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / ".gitignore").write_text("module.rs\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", ".gitignore"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "-c",
                    "user.name=LocalTest",
                    "-c",
                    "user.email=local@example.invalid",
                    "commit",
                    "-qm",
                    "ignore module",
                ],
                check=True,
            )
            (repo / "module.rs").write_text(
                "ignored attacker controlled file", encoding="utf-8"
            )
            self.assertTrue(mod.git_snapshot(repo)["clean"])
            result = mod.required_file_pin(repo, "module.rs")
            self.assertTrue(result["present"])
            self.assertFalse(result["pinned"])
            self.assertEqual(result["reason"], "NOT_A_SINGLE_TRACKED_REGULAR_FILE")

    def test_symlinked_parent_and_path_traversal_are_not_pinned(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            repo = base / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            outside = base / "outside"
            outside.mkdir()
            (outside / "module.rs").write_text("external", encoding="utf-8")
            (repo / "src").symlink_to(outside)
            self.assertEqual(
                mod.required_file_pin(repo, "src/module.rs")["reason"],
                "SYMLINKED_SOURCE_PATH",
            )
            self.assertEqual(
                mod.required_file_pin(repo, "../outside/module.rs")["reason"],
                "UNSAFE_RELATIVE_PATH",
            )

    def test_symlinked_required_file_blocks_stage_despite_mocked_green_checks(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            roots = {"hepta": base / "hepta", "runtime": base / "runtime"}
            for path in roots.values():
                path.mkdir()
                subprocess.run(["git", "init", "-q", str(path)], check=True)
            for stage in mod.STAGES.values():
                for repo, rel in stage["required"]:
                    path = roots[repo] / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("tracked regular", encoding="utf-8")
            target = roots["hepta"] / mod.STAGES["P0"]["required"][0][1]
            target.unlink()
            external = base / "external.rs"
            external.write_text("unreviewed", encoding="utf-8")
            target.symlink_to(external)
            for path in roots.values():
                subprocess.run(["git", "-C", str(path), "add", "."], check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(path),
                        "-c",
                        "user.name=LocalTest",
                        "-c",
                        "user.email=local@example.invalid",
                        "commit",
                        "-qm",
                        "baseline",
                    ],
                    check=True,
                )
            with (
                patch.object(mod, "run_check", return_value={"status": "PASS_LOCAL"}),
                patch.object(
                    sys,
                    "argv",
                    [
                        "run",
                        "--hepta",
                        str(roots["hepta"]),
                        "--runtime",
                        str(roots["runtime"]),
                        "--report-dir",
                        str(base / "results"),
                        "--execute-checks",
                    ],
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = mod.main()
            self.assertEqual(code, 2)
            report = json.loads(
                next((base / "results").glob("run-*/acceptance.json")).read_text()
            )
            self.assertEqual(
                report["stages"]["P0"]["status"], "BLOCKED_SOURCE_UNPINNED"
            )
            self.assertEqual(report["stages"]["P0"]["checks"], [])
            self.assertEqual(
                report["stages"]["P0"]["files"][0]["reason"], "SYMLINKED_SOURCE_PATH"
            )
            self.assertFalse(report["production_qualified"])


if __name__ == "__main__":
    unittest.main()
