"""Exercise exact event identity and the final freshness shell without live writes."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

from scripts import hepta_ci_merge_identity as identity

ROOT = Path(__file__).resolve().parents[1]
REPO = "TrillionniumFoundation/hepta-private-ci"
EVENT, BASE, SOURCE, TREE, NEW_BASE = (value * 40 for value in "abcde")
COMMIT = {
    "sha": EVENT,
    "parents": [{"sha": BASE}, {"sha": SOURCE}],
    "tree": {"sha": TREE},
}
REF = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": BASE}}


class MergeIdentityTests(unittest.TestCase):
    def invoke(self, mode, *, response=None, error=None, overrides=None, attempt="1"):
        values = {
            "repository": REPO,
            "pr-number": "8906",
            "event-name": "pull_request",
            "event-merge-sha": EVENT,
            "base-sha": BASE,
            "source-sha": SOURCE,
        }
        if mode == "current-base":
            values.update({"base-ref": "main", "qualification-result": "success"})
        values.update(overrides or {})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output, environment = root / "receipt.json", root / "env"
            argv = [mode, "--output", str(output)]
            if mode == "event":
                argv.extend(["--github-env", str(environment)])
            for key, value in values.items():
                argv.extend(["--" + key, value])

            def git(*args):
                if args == ("merge-tree", "--write-tree", BASE, SOURCE):
                    return TREE
                if args == ("check-ref-format", "refs/heads/main"):
                    return ""
                raise AssertionError(f"unexpected Git request: {args}")

            with (
                patch.object(
                    identity, "api", side_effect=error, return_value=response
                ) as api,
                patch.object(identity, "git", side_effect=git),
                patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": attempt}),
                redirect_stdout(io.StringIO()),
            ):
                status = identity.main(argv)
            record = json.loads(output.read_text())
            exported = environment.read_text() if environment.exists() else ""
            return status, record, api.call_args_list, exported

    def test_valid_event_uses_exact_object_even_if_the_live_merge_ref_has_moved(self):
        status, record, calls, exported = self.invoke("event", response=COMMIT)
        self.assertEqual(status, 0)
        self.assertEqual(
            [call.args for call in calls], [(f"repos/{REPO}/git/commits/{EVENT}",)]
        )
        self.assertTrue(record["event_identity_verified"])
        self.assertFalse(record["current_base_checked"])
        self.assertEqual(record["base_sha"], BASE)
        self.assertEqual(
            exported,
            f"GITHUB_PROSPECTIVE_MERGE_SHA={EVENT}\nGITHUB_PROSPECTIVE_MERGE_TREE={TREE}\n",
        )

    def test_wrong_event_object_sha_is_rejected(self):
        commit = deepcopy(COMMIT)
        commit["sha"] = NEW_BASE
        status, record, _, exported = self.invoke("event", response=commit)
        self.assertEqual(status, 1)
        self.assertFalse(record["event_identity_verified"])
        self.assertEqual(exported, "")

    def test_wrong_base_source_order_and_parent_count_are_rejected(self):
        for parents in (
            [NEW_BASE, SOURCE],
            [BASE, NEW_BASE],
            [SOURCE, BASE],
            [BASE],
            [BASE, SOURCE, NEW_BASE],
        ):
            with self.subTest(parents=parents):
                commit = deepcopy(COMMIT)
                commit["parents"] = [{"sha": parent} for parent in parents]
                status, record, _, exported = self.invoke("event", response=commit)
                self.assertEqual(status, 1)
                self.assertEqual(record["status"], "failed")
                self.assertEqual(record["observed_merge"]["parents"], commit["parents"])
                self.assertEqual(exported, "")

    def test_wrong_merge_tree_is_rejected(self):
        commit = deepcopy(COMMIT)
        commit["tree"]["sha"] = NEW_BASE
        status, record, _, exported = self.invoke("event", response=commit)
        self.assertEqual(status, 1)
        self.assertEqual(record["expected_tree"], TREE)
        self.assertEqual(exported, "")

    def test_missing_event_sha_rejects_before_any_lookup(self):
        status, record, calls, exported = self.invoke(
            "event", overrides={"event-merge-sha": ""}
        )
        self.assertEqual(status, 1)
        self.assertEqual(record["error"], "invalid event_merge_sha")
        self.assertEqual(calls, [])
        self.assertEqual(exported, "")

    def test_missing_event_object_retains_failure_without_live_ref_fallback(self):
        status, record, calls, exported = self.invoke(
            "event", error=OSError("event object unavailable")
        )
        self.assertEqual(status, 1)
        self.assertEqual(record["status"], "failed")
        self.assertEqual(
            [call.args for call in calls], [(f"repos/{REPO}/git/commits/{EVENT}",)]
        )
        self.assertEqual(exported, "")

    def test_old_rerun_keeps_event_identity_and_cannot_adopt_a_new_base(self):
        status, event, _, _ = self.invoke("event", response=COMMIT, attempt="2")
        self.assertEqual(status, 0)
        self.assertEqual(event["event_merge_sha"], EVENT)
        self.assertEqual(event["base_sha"], BASE)
        self.assertEqual(event["run_attempt"], "2")
        ref = deepcopy(REF)
        ref["object"]["sha"] = NEW_BASE
        status, final, _, _ = self.invoke("current-base", response=ref, attempt="2")
        self.assertEqual(status, 1)
        self.assertEqual(final["base_sha"], BASE)
        self.assertFalse(final["architecture_gate_eligible"])

    def test_final_current_base_and_successful_matrix_are_both_required(self):
        status, record, calls, _ = self.invoke("current-base", response=REF)
        self.assertEqual(status, 0)
        self.assertEqual(
            [call.args for call in calls], [(f"repos/{REPO}/git/ref/heads/main",)]
        )
        self.assertTrue(record["current_base_matches_event"])
        self.assertTrue(record["architecture_gate_eligible"])
        for result in ("failure", "cancelled", "skipped"):
            with self.subTest(result=result):
                status, record, _, _ = self.invoke(
                    "current-base",
                    response=REF,
                    overrides={"qualification-result": result},
                )
                self.assertEqual(status, 1)
                self.assertTrue(record["current_base_matches_event"])
                self.assertFalse(record["architecture_gate_eligible"])

    def test_wrong_final_branch_or_object_type_cannot_supply_freshness(self):
        for override in (
            {"ref": "refs/heads/other"},
            {"object": {"type": "tag", "sha": BASE}},
            {"object": {"type": "commit", "sha": NEW_BASE}},
        ):
            with self.subTest(override=override):
                status, record, _, _ = self.invoke(
                    "current-base", response={**REF, **override}
                )
                self.assertEqual(status, 1)
                self.assertFalse(record["architecture_gate_eligible"])


class FinalWorkflowGateTests(unittest.TestCase):
    def run_final_step(self, *, observed_base, result="success"):
        workflow = (
            ROOT / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text()
        required = workflow.split("  required:\n", 1)[1]
        self.assertIn("if: ${{ always() }}", required)
        self.assertIn("needs: qualification", required)
        block = required.split("      - name: Require both exact-candidate lanes\n", 1)[
            1
        ]
        block = block.split("      - name:", 1)[0]
        self.assertNotIn("        if:", block)
        self.assertNotIn("continue-on-error", required)
        shell = textwrap.dedent(block.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ref = deepcopy(REF)
            ref["object"]["sha"] = observed_base
            (root / "ref.json").write_text(json.dumps(ref))
            wrapper = root / "python3"
            wrapper.write_text(
                f"#!{sys.executable}\n"
                + textwrap.dedent("""
                import json, os, sys
                from pathlib import Path
                sys.path.insert(0, os.environ["CANDIDATE_ROOT"])
                from scripts import hepta_ci_merge_identity as identity
                assert sys.argv[1] == "scripts/hepta_ci_merge_identity.py"
                def api(endpoint):
                    Path(os.environ["TRACE"]).write_text(endpoint)
                    return json.loads(Path(os.environ["REF_FIXTURE"]).read_text())
                def git(*args):
                    assert args == ("check-ref-format", "refs/heads/main")
                    return ""
                identity.api, identity.git = api, git
                raise SystemExit(identity.main(sys.argv[2:]))
                """)
            )
            wrapper.chmod(0o700)
            env = dict(
                os.environ,
                PATH=directory + os.pathsep + os.environ["PATH"],
                CANDIDATE_ROOT=str(ROOT),
                REPO=REPO,
                PR_NUMBER="8906",
                EVENT_NAME="pull_request",
                EVENT_MERGE_SHA=EVENT,
                EVENT_BASE_REF="main",
                SOURCE_SHA=SOURCE,
                BASE_SHA=BASE,
                RESULT=result,
                RUNNER_TEMP=directory,
                REF_FIXTURE=str(root / "ref.json"),
                TRACE=str(root / "trace"),
                RUN_NATIVE="false",
                IDENTICAL_TREE="true",
                PYTHONDONTWRITEBYTECODE="1",
            )
            process = subprocess.run(
                ["bash", "-c", shell],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            receipt = json.loads(
                (root / "hepta-command-records/current-base-freshness.json").read_text()
            )
            self.assertEqual(
                (root / "trace").read_text(), f"repos/{REPO}/git/ref/heads/main"
            )
            return process, receipt

    def test_successful_source_and_identical_tree_cannot_bypass_final_base_drift(self):
        process, receipt = self.run_final_step(observed_base=NEW_BASE)
        self.assertNotEqual(process.returncode, 0)
        self.assertFalse(receipt["architecture_gate_eligible"])

    def test_final_workflow_still_requires_both_exact_lanes(self):
        process, receipt = self.run_final_step(observed_base=BASE, result="failure")
        self.assertNotEqual(process.returncode, 0)
        self.assertFalse(receipt["architecture_gate_eligible"])

    def test_final_workflow_accepts_only_successful_lanes_and_unchanged_base(self):
        process, receipt = self.run_final_step(observed_base=BASE)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue(receipt["architecture_gate_eligible"])


class SyntheticTreeBindingTests(unittest.TestCase):
    def bind(self, *, synthetic_tree=TREE, checkout_tree=TREE):
        workflow = (
            ROOT / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text()
        block = workflow.split("      - name: Bind tested identity\n", 1)[1]
        block = block.split("      - name:", 1)[0]
        shell = textwrap.dedent(block.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wrapper = root / "git"
            wrapper.write_text(
                f"#!{sys.executable}\n"
                + textwrap.dedent("""
                import os, sys
                args = sys.argv[1:]
                if args == ["rev-parse", "HEAD"]:
                    print(os.environ["CANDIDATE"])
                elif args == ["rev-parse", "HEAD^{tree}"]:
                    print(os.environ["CHECKOUT_TREE"])
                elif args != ["diff", "--check"]:
                    raise SystemExit(93)
                """)
            )
            wrapper.chmod(0o700)
            environment = root / "environment"
            process = subprocess.run(
                ["bash", "-c", shell],
                cwd=ROOT,
                env=dict(
                    os.environ,
                    PATH=directory + os.pathsep + os.environ["PATH"],
                    CANDIDATE=EVENT,
                    CANDIDATE_TREE=synthetic_tree,
                    CHECKOUT_TREE=checkout_tree,
                    GITHUB_PROSPECTIVE_MERGE_TREE=TREE,
                    LANE="base-merge",
                    GITHUB_ENV=str(environment),
                ),
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            exported = environment.read_text() if environment.exists() else ""
            return process, exported

    def test_synthetic_output_tree_must_match_event_tree(self):
        process, exported = self.bind(synthetic_tree=NEW_BASE)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(exported, "")

    def test_actual_checkout_tree_must_match_event_tree(self):
        process, exported = self.bind(checkout_tree=NEW_BASE)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(exported, "")

    def test_exact_synthetic_tree_can_bind_the_tested_identity(self):
        process, exported = self.bind()
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(exported, f"TESTED_SHA={EVENT}\nHEPTA_CI_LANE=base-merge\n")


if __name__ == "__main__":
    unittest.main()
