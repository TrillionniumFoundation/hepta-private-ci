#!/usr/bin/env python3
"""Exercise required HIA admission and the workflow's real source guard."""

import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import textwrap
import unittest

from hepta_blocking_ci_fanin import EXPECTED_JOBS, allowed_skipped, check


WORKFLOWS = Path(__file__).resolve().parents[1] / "workflows"
BLOCKING = (WORKFLOWS / "blocking-ci.yml").read_text()
HIA = (WORKFLOWS / "hia-native.yml").read_text()


def job(source: str, name: str) -> str:
    match = re.search(
        rf"^  {re.escape(name)}:\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|\Z)",
        source,
        re.MULTILINE | re.DOTALL,
    )
    if match is None:
        raise AssertionError(f"missing workflow job: {name}")
    return match[1]


def controller_files(root: Path, workflow: str) -> list[Path]:
    section = re.search(
        r"^      - name: Test validation orchestration\n.*?^        run: \|\n(.*?)(?=^      - |\Z)",
        workflow,
        re.MULTILINE | re.DOTALL,
    )
    if section is None:
        raise ValueError("missing HIA orchestration step")
    paths = []
    for line in textwrap.dedent(section[1]).splitlines():
        if not line.strip():
            continue
        args = shlex.split(line)
        if args and args[0] == "CODEX_REPO_ROOT=$PWD":
            args = args[1:]
        if len(args) != 2 or args[0] != "python3":
            raise ValueError("unrecognized HIA controller command: " + line)
        relative = Path(args[1])
        if relative.is_absolute() or ".." in relative.parts or relative.suffix != ".py":
            raise ValueError("invalid HIA controller path: " + str(relative))
        path = root / relative
        if not path.is_file():
            raise ValueError("missing HIA controller file: " + str(relative))
        paths.append(relative)
    if not paths or len(paths) != len(set(paths)):
        raise ValueError("empty or repeated HIA controller inventory")
    return paths


class RequiredHiaTests(unittest.TestCase):
    def test_all_declared_hia_orchestration_controllers_exist(self):
        paths = controller_files(WORKFLOWS.parents[1], HIA)
        self.assertGreaterEqual(len(paths), 29)
        self.assertIn(Path("hia/tests/test_ndu_pareto_consumer_oracle.py"), paths)
        self.assertIn(Path("scripts/codex_package/test_hia.py"), paths)

    def test_controller_inventory_refuses_missing_nonfile_and_hidden_entries(self):
        workflow = (
            "      - name: Test validation orchestration\n"
            "        working-directory: source\n"
            "        run: |\n"
            "          python3 hia/tests/present.py\n"
            "          python3 hia/tests/required.py\n"
        )
        with tempfile.TemporaryDirectory(
            prefix="hia-controller-inventory-"
        ) as temporary:
            root = Path(temporary)
            tests = root / "hia/tests"
            tests.mkdir(parents=True)
            (tests / "present.py").write_text("# fixture\n")
            with self.assertRaisesRegex(
                ValueError, "missing HIA controller file: hia/tests/required.py"
            ):
                controller_files(root, workflow)
            (tests / "required.py").mkdir()
            with self.assertRaisesRegex(ValueError, "missing HIA controller file"):
                controller_files(root, workflow)
            (tests / "required.py").rmdir()
            (tests / "required.py").write_text("# fixture\n")
            self.assertEqual(
                controller_files(root, workflow),
                [
                    Path("hia/tests/present.py"),
                    Path("hia/tests/required.py"),
                ],
            )
            with self.assertRaisesRegex(
                ValueError, "unrecognized HIA controller command"
            ):
                controller_files(
                    root, workflow.replace("python3 hia/tests/required.py", "true")
                )
            with self.assertRaisesRegex(
                ValueError, "repeated HIA controller inventory"
            ):
                controller_files(root, workflow.replace("required.py", "present.py"))

    def test_native_and_full_scopes_require_hia_success(self):
        for scope in (
            ("true", "false", "false"),
            ("true", "false", "true"),
            ("true", "true", "true"),
        ):
            allowed = allowed_skipped(*scope)
            needs = {
                name: {"result": "skipped" if name in allowed else "success"}
                for name in EXPECTED_JOBS
            }
            check(needs, *scope)
            self.assertNotIn("hia-native", allowed)
            for outcome in ("skipped", "failure", "cancelled"):
                with self.subTest(scope=scope, outcome=outcome):
                    needs["hia-native"]["result"] = outcome
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, *scope)
            del needs["hia-native"]
            with self.assertRaisesRegex(ValueError, "dependency set"):
                check(needs, *scope)

    def test_static_scope_can_skip_but_cannot_hide_failed_hia(self):
        scope = ("false", "false", "false")
        allowed = allowed_skipped(*scope)
        self.assertIn("hia-native", allowed)
        needs = {
            name: {"result": "skipped" if name in allowed else "success"}
            for name in EXPECTED_JOBS
        }
        check(needs, *scope)
        for outcome in ("failure", "cancelled"):
            with self.subTest(outcome=outcome):
                needs["hia-native"]["result"] = outcome
                with self.assertRaisesRegex(ValueError, "did not succeed"):
                    check(needs, *scope)

    def test_required_job_keeps_all_dependencies_and_calls_complete_workflow(self):
        required = job(BLOCKING, "required")
        actual = re.findall(r"^      - ([A-Za-z0-9_-]+)$", required, re.MULTILINE)
        self.assertEqual(len(actual), len(set(actual)))
        self.assertEqual(set(actual), EXPECTED_JOBS)
        self.assertEqual(
            set(actual) - {"hia-native"},
            {
                "scope",
                "hepta-contract-gate",
                "bazel",
                "blob-size-policy",
                "cargo-deny",
                "codespell",
                "repo-checks",
                "rust-ci",
                "sdk",
                "hepta-scoped",
                "windows-scope-wal",
                "lightweight",
            },
        )
        call = job(BLOCKING, "hia-native")
        self.assertIn("needs: scope", call)
        self.assertIn("if: needs.scope.outputs.native == 'true'", call)
        self.assertIn("uses: ./.github/workflows/hia-native.yml", call)
        self.assertIn(
            "source_revision: ${{ github.event.pull_request.head.sha || github.sha }}",
            call,
        )
        self.assertIn("secrets: inherit", call)
        self.assertIn(
            "python3 .github/scripts/test_hepta_hia_required.py", job(BLOCKING, "scope")
        )
        self.assertIn("  workflow_call:\n    inputs:\n      source_revision:", HIA)
        self.assertIn("        required: true\n        type: string", HIA)
        for event in ("workflow_dispatch", "pull_request", "push"):
            self.assertIn(f"  {event}:\n", HIA)

    def test_all_source_checkouts_and_evidence_bind_requested_revision(self):
        revision = "${{ inputs.source_revision || github.sha }}"
        self.assertEqual(HIA.count("          ref: " + revision), 2)
        self.assertEqual(HIA.count('EXPECTED_REVISION: "' + revision + '"'), 2)
        self.assertNotIn("ref: ${{ github.sha }}", HIA)
        self.assertNotIn('EXPECTED_REVISION: "${{ github.sha }}"', HIA)
        for name in ("consumers", "native"):
            source = job(HIA, name)
            self.assertIn("- name: Verify exact qualification source", source)
            self.assertIn('REQUESTED_REVISION: "${{ inputs.source_revision }}"', source)
            self.assertIn(
                'EVENT_HEAD_REVISION: "${{ github.event.pull_request.head.sha || github.sha }}"',
                source,
            )
            self.assertIn('WORKFLOW_REVISION: "${{ github.sha }}"', source)

    def test_called_standalone_and_parent_concurrency_are_distinct(self):
        group = re.search(r'^  group: "(.*)"$', HIA, re.MULTILINE).group(1)
        self.assertEqual(
            group,
            "${{ github.workflow }}::${{ github.event.pull_request.head.ref || github.ref_name }}",
        )
        self.assertIn("  cancel-in-progress: true", HIA)
        caller = re.search(r"^name: (.+)$", BLOCKING, re.MULTILINE).group(1)
        standalone = re.search(r"^name: (.+)$", HIA, re.MULTILINE).group(1)
        parent_group = re.search(r"^  group: (.+)$", BLOCKING, re.MULTILINE).group(1)
        branch_expression = (
            "${{ github.event.pull_request.head.ref || github.ref_name }}"
        )
        for branch in ("rewrite/hia-native", "main"):
            with self.subTest(branch=branch):
                called = group.replace("${{ github.workflow }}", caller).replace(
                    branch_expression, branch
                )
                direct = group.replace("${{ github.workflow }}", standalone).replace(
                    branch_expression, branch
                )
                parent = parent_group.replace(branch_expression, branch)
                self.assertEqual(len({called, direct, parent}), 3)

    def test_workflow_source_guards_execute_against_real_git_commits(self):
        guards = re.findall(
            r"^      - name: Verify exact qualification source\n.*?^        run: \|\n(.*?)(?=^      - |\Z)",
            HIA,
            re.MULTILINE | re.DOTALL,
        )
        self.assertEqual(len(guards), 2)
        self.assertEqual(guards[0], guards[1])
        script = textwrap.dedent(guards[0])
        with tempfile.TemporaryDirectory(prefix="hia-required-source-") as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            subprocess.run(["git", "init", "--quiet", str(source)], check=True)
            revisions = []
            for content in ("base\n", "head\n"):
                (source / "fixture").write_text(content)
                subprocess.run(["git", "-C", str(source), "add", "fixture"], check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(source),
                        "-c",
                        "user.name=CI fixture",
                        "-c",
                        "user.email=ci-fixture@example.invalid",
                        "commit",
                        "--quiet",
                        "-m",
                        content.strip(),
                    ],
                    check=True,
                )
                revisions.append(
                    subprocess.check_output(
                        ["git", "-C", str(source), "rev-parse", "HEAD"],
                        text=True,
                    ).strip()
                )
            base, head = revisions
            scenarios = (
                (head, head, base, None),
                ("", base, head, None),
                (base, head, head, "caller event head"),
                (base, base, head, "checkout differs"),
                ("", head, base, "checkout differs"),
                ("main", "main", head, "exact commit SHA"),
                ("A" * 40, "A" * 40, head, "exact commit SHA"),
                (head + "\n", head + "\n", head, "exact commit SHA"),
                ("", head, "", "exact commit SHA"),
            )
            for requested, event_head, workflow_revision, failure in scenarios:
                with self.subTest(
                    requested=requested,
                    event_head=event_head,
                    workflow_revision=workflow_revision,
                ):
                    result = subprocess.run(
                        ["bash", "-e", "-c", script],
                        cwd=root,
                        text=True,
                        capture_output=True,
                        env={
                            **os.environ,
                            "REQUESTED_REVISION": requested,
                            "EVENT_HEAD_REVISION": event_head,
                            "WORKFLOW_REVISION": workflow_revision,
                        },
                    )
                    if failure is None:
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(failure, result.stderr)


if __name__ == "__main__":
    unittest.main()
