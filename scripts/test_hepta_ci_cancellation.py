"""Exercise source-isolated CI cancellation and the real terminal gates."""

import json
import os
from pathlib import Path
import re
import subprocess
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"
GROUPED = ("blocking-ci.yml", "hepta-architecture-convergence.yml", "v8-canary.yml")
REQUIRED = {
    "blocking-ci.yml": "required",
    "hepta-architecture-convergence.yml": "required",
    "postmerge-ci.yml": "results",
    "rust-ci-full.yml": "results",
}


def group_for(name, *, source_repo, source_ref, source_sha, event="pull_request"):
    workflow = (WORKFLOWS / name).read_text()
    template = re.search(r"^  group: (.+)$", workflow, re.MULTILINE).group(1)
    values = {
        "github.workflow": re.search(r"^name: (.+)$", workflow, re.MULTILINE).group(1),
        "github.repository": "fixture/upstream",
        "github.ref_name": "37/merge" if event == "pull_request" else source_ref,
        "github.sha": source_sha,
        "github.event.pull_request.head.repo.full_name": source_repo
        if event == "pull_request"
        else "",
        "github.event.pull_request.head.ref": source_ref
        if event == "pull_request"
        else "",
        "github.event.pull_request.head.sha": source_sha
        if event == "pull_request"
        else "",
    }

    def expand(match):
        # These workflow keys use only context lookups and GitHub's || fallback.
        terms = [term.strip() for term in match.group(1).split("||")]
        for term in terms:
            if term not in values:
                raise AssertionError(f"unhandled concurrency expression: {term}")
            if values[term]:
                return values[term]
        return ""

    return re.sub(r"\$\{\{\s*(.*?)\s*\}\}", expand, template).casefold()


def required_block(name):
    workflow = (WORKFLOWS / name).read_text()
    return workflow.split(f"\n  {REQUIRED[name]}:\n", 1)[1]


def runs_after_dependencies(name, *, cancelled):
    expression = re.search(r"^    if: (.+)$", required_block(name), re.MULTILINE).group(
        1
    )
    if expression.startswith("${{") and expression.endswith("}}"):
        expression = expression[3:-2].strip()
    # Restrict the evaluator to the observed GitHub status-function forms.
    # Unlike default success(), both forms still run after dependency failure.
    if expression == "always()":
        return True
    if expression == "!cancelled()":
        return not cancelled
    raise AssertionError(f"unhandled required condition: {expression}")


class SourceCancellationTests(unittest.TestCase):
    def test_forks_with_identical_branch_names_do_not_cancel_each_other(self):
        for name in GROUPED:
            with self.subTest(workflow=name):
                first = group_for(
                    name,
                    source_repo="fixture/fork-a",
                    source_ref="work/shared",
                    source_sha="1" * 40,
                )
                second = group_for(
                    name,
                    source_repo="fixture/fork-b",
                    source_ref="work/shared",
                    source_sha="2" * 40,
                )
                self.assertNotEqual(first, second)

    def test_push_or_manual_run_and_same_repository_pr_share_the_source_group(self):
        for name in GROUPED:
            with self.subTest(workflow=name):
                pr = group_for(
                    name,
                    source_repo="fixture/upstream",
                    source_ref="main",
                    source_sha="1" * 40,
                )
                manual = group_for(
                    name,
                    source_repo="fixture/upstream",
                    source_ref="main",
                    source_sha="1" * 40,
                    event="workflow_dispatch",
                )
                self.assertEqual(pr, manual)

    def test_a_new_head_only_supersedes_the_same_source_branch(self):
        for name in GROUPED:
            with self.subTest(workflow=name):
                old = group_for(
                    name,
                    source_repo="fixture/fork-a",
                    source_ref="work/shared",
                    source_sha="1" * 40,
                )
                new = group_for(
                    name,
                    source_repo="fixture/fork-a",
                    source_ref="work/shared",
                    source_sha="2" * 40,
                )
                other = group_for(
                    name,
                    source_repo="fixture/fork-a",
                    source_ref="work/other",
                    source_sha="2" * 40,
                )
                self.assertEqual(old, new)
                self.assertNotEqual(new, other)

    def test_required_jobs_stop_when_the_workflow_is_cancelled(self):
        for name in REQUIRED:
            with self.subTest(workflow=name):
                self.assertFalse(runs_after_dependencies(name, cancelled=True))

    def test_required_jobs_still_run_after_dependency_failure(self):
        for name in REQUIRED:
            with self.subTest(workflow=name):
                self.assertTrue(runs_after_dependencies(name, cancelled=False))

    def test_blocking_terminal_gate_rejects_failed_or_cancelled_dependencies(self):
        block = required_block("blocking-ci.yml")
        expected = json.loads(
            re.search(r"^          EXPECTED_NEEDS: '(.+)'$", block, re.MULTILINE).group(
                1
            )
        )
        shell = textwrap.dedent(block.split("        run: |\n", 1)[1])
        cases = [
            (None, "success"),
            *(
                (name, status)
                for name in expected
                for status in ("failure", "cancelled")
            ),
        ]
        for dependency, status in cases:
            with self.subTest(dependency=dependency, status=status):
                needs = {name: {"result": "success"} for name in expected}
                if dependency is not None:
                    needs[dependency]["result"] = status
                code = 0 if status == "success" else 1
                env = dict(
                    os.environ,
                    NEEDS=json.dumps(needs),
                    EXPECTED_NEEDS=json.dumps(expected),
                )
                env.update(
                    {
                        name: "true"
                        for name in (
                            "NATIVE",
                            "FULL_REPO",
                            "PON_PAIR",
                            "LEARNING",
                            "RUNTIME_CODEX",
                            "CHAT_OWNER",
                        )
                    }
                )
                result = subprocess.run(
                    ["bash", "-c", shell],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=10,
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)

    def test_architecture_terminal_gate_rejects_failed_or_cancelled_lanes(self):
        shell = textwrap.dedent(
            required_block("hepta-architecture-convergence.yml").split(
                "        run: |\n", 1
            )[1]
        )
        for status, code in (("success", 0), ("failure", 1), ("cancelled", 1)):
            with self.subTest(status=status):
                result = subprocess.run(
                    ["bash", "-e", "-c", shell],
                    cwd=ROOT,
                    env=dict(os.environ, RESULT=status),
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=10,
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)

    def test_postmerge_and_full_terminal_gates_check_every_dependency(self):
        for name in ("postmerge-ci.yml", "rust-ci-full.yml"):
            block = required_block(name)
            needs_text = block.split("    needs:\n", 1)[1].split("    if:", 1)[0]
            dependencies = re.findall(r"[a-z][a-z0-9_-]*", needs_text)
            self.assertTrue(dependencies)
            self.assertEqual(len(dependencies), len(set(dependencies)))
            if name == "postmerge-ci.yml":
                shell = block.split("        run: ", 1)[1].strip()
            else:
                shell = textwrap.dedent(
                    block.split("        run: |\n", 1)[1].split("      - name:", 1)[0]
                )
            cases = [
                (None, "success"),
                *(
                    (dep, status)
                    for dep in dependencies
                    for status in ("failure", "cancelled")
                ),
            ]
            for dependency, status in cases:
                with self.subTest(workflow=name, dependency=dependency, status=status):
                    needs = {dep: {"result": "success"} for dep in dependencies}
                    if dependency is not None:
                        needs[dependency]["result"] = status

                    def expand(match):
                        return needs[match.group(1)]["result"]

                    rendered = re.sub(
                        r"\$\{\{\s*needs\.([a-z0-9_-]+)\.result\s*\}\}", expand, shell
                    )
                    self.assertNotIn("${{", rendered)
                    result = subprocess.run(
                        ["bash", "-e", "-c", rendered],
                        cwd=ROOT,
                        env=dict(os.environ, NEEDS=json.dumps(needs)),
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=10,
                    )
                    self.assertEqual(
                        result.returncode,
                        0 if status == "success" else 1,
                        result.stdout + result.stderr,
                    )


if __name__ == "__main__":
    unittest.main()
