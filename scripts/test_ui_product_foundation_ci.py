"""Retain the exact 85c03628 UI recipe contract without reactivating its CI.

The workflow, action and dependency/transport assertions below refer to that
historical source. They do not qualify today's CI, dependency closure or UI.
The current selectors are documented in apps/hepta-control-ui/CI_BOUNDARY.md.
"""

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
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

HISTORICAL_UI_REVISION = "85c03628f108290a02ae1ee48a6b5711352cbc38"
HISTORICAL_WORKFLOW = (
    ROOT / "apps/hepta-control-ui/test/fixtures/ui-product-foundation.85c03628.yml.txt"
)
HISTORICAL_WORKFLOW_SHA256 = (
    "1593ea0c27030672472b0554d3dc5d426e984ee8cf6bc3190fb71d02492d8f94"
)


def historical_workflow():
    payload = HISTORICAL_WORKFLOW.read_bytes()
    if hashlib.sha256(payload).hexdigest() != HISTORICAL_WORKFLOW_SHA256:
        raise AssertionError("historical UI recipe bytes changed")
    return payload.decode("utf-8")


def historical_source(path, expected_blob, revision=HISTORICAL_UI_REVISION):
    payload = subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "-C",
            str(ROOT),
            "show",
            f"{revision}:{path}",
        ],
        env={
            **os.environ,
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
        },
    )
    blob = hashlib.sha1(f"blob {len(payload)}\0".encode("ascii") + payload).hexdigest()
    if blob != expected_blob:
        raise AssertionError("historical UI source blob changed")
    return payload.decode("utf-8")


@unittest.skipUnless(os.name == "posix", "Ubuntu workflow shell integration")
class ProductUiMergeCheckoutTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.origin = self.root / "origin"
        self.git(self.root, "init", "-q", "-b", "main", str(self.origin))
        (self.origin / "base.txt").write_text("base\n")
        self.git(self.origin, "add", "base.txt")
        self.git(self.origin, "commit", "-qm", "base")
        self.base = self.git(self.origin, "rev-parse", "HEAD").strip()
        self.git(self.origin, "switch", "-qc", "source")
        (self.origin / "ui.txt").write_text("source\n")
        self.git(self.origin, "add", "ui.txt")
        self.git(self.origin, "commit", "-qm", "source")
        self.source = self.git(self.origin, "rev-parse", "HEAD").strip()
        action = historical_source(
            ".github/actions/hepta-synthetic-merge/action.yml",
            "905fc5039016ac7aaadbb857c0a7b94bb594f7ce",
        )
        self.script = textwrap.dedent(action.split("run: |\n", 1)[1])

    @staticmethod
    def git(cwd, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=fixture",
                "-c",
                "user.email=fixture@invalid",
                *args,
            ],
            cwd=cwd,
            text=True,
            stderr=subprocess.PIPE,
        )

    def merge_with_depth(self, depth, name):
        checkout = self.root / name
        depth_args = ["--depth", str(depth)] if depth else []
        self.git(
            self.root,
            "clone",
            "--quiet",
            *depth_args,
            "--branch",
            "source",
            self.origin.as_uri(),
            str(checkout),
        )
        env = dict(
            os.environ,
            BASE_SHA=self.base,
            SOURCE_SHA=self.source,
            PR_NUMBER="1",
            AUTHOR_NAME="fixture",
            AUTHOR_EMAIL="fixture@invalid",
            MESSAGE="fixture merge",
            GITHUB_OUTPUT=str(self.root / f"{name}-outputs"),
        )
        return checkout, subprocess.run(
            ["bash", "-c", self.script],
            cwd=checkout,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_shallow_checkout_cannot_supply_the_immutable_base(self):
        _, result = self.merge_with_depth(1, "shallow")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(self.base, result.stderr)

    def test_product_caller_history_constructs_exact_two_parent_source_tree(self):
        workflow = historical_workflow()
        checkout = workflow.split("- uses: actions/checkout@", 1)[1].split(
            "      - ", 1
        )[0]
        depth = re.search(r"fetch-depth:\s*(\d+)", checkout)
        directory, result = self.merge_with_depth(
            int(depth.group(1)) if depth else 1, "caller"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        merged = self.git(directory, "rev-parse", "HEAD").strip()
        self.assertEqual(
            self.git(directory, "rev-list", "--parents", "-n", "1", "HEAD").strip(),
            f"{merged} {self.base} {self.source}",
        )
        self.assertEqual(
            self.git(directory, "rev-parse", "HEAD^{tree}"),
            self.git(self.origin, "rev-parse", "source^{tree}"),
        )


class ProductGatewayWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = historical_workflow()

    def test_actual_entry_runs_between_default_and_fixture_renderers(self):
        steps = [
            "- id: default_browser",
            "- id: product_gateway_build",
            "- id: product_gateway_transport_tests",
            "- id: product_gateway_browser",
            "- id: fixture_build",
        ]
        positions = [self.workflow.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("--config=playwright.product.config.mjs", self.workflow)
        self.assertIn("product-status-results.json", self.workflow)
        self.assertIn("ui_product_preview.hepta-build.json", self.workflow)

    def test_backend_pin_is_source_bound_and_event_pair_unchanged(self):
        self.assertIn("RUSTUP_TOOLCHAIN: 1.95.0", self.workflow)
        self.assertIn(
            'BACKEND_TOOLCHAIN="$(python3 apps/hepta-control-ui/tools/build-product-preview.py --print-toolchain)"',
            self.workflow,
        )
        self.assertIn(
            'rustup toolchain install "$BACKEND_TOOLCHAIN" --profile minimal',
            self.workflow,
        )
        self.assertNotRegex(self.workflow, r'echo "RUSTUP_TOOLCHAIN=.*>>')
        self.assertIn(
            "base-sha: ${{ github.event.pull_request.base.sha }}", self.workflow
        )
        self.assertIn(
            "source-sha: ${{ github.event.pull_request.head.sha }}", self.workflow
        )
        self.assertIn("contents: read", self.workflow)
        self.assertNotIn("contents: write", self.workflow)

    def test_gateway_dependency_closure_and_embedded_inputs_have_triggers(self):
        from hepta_ci_dependencies import graph, matches

        revision = HISTORICAL_UI_REVISION
        with patch.dict(
            os.environ,
            {"GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
        ):
            dependency_graph = graph(ROOT, revision)
        self.assertFalse(dependency_graph.conservative)
        gateway = "codex-hepta-native-gateway"
        closure = {gateway}
        while True:
            expanded = closure | {
                dependency
                for dependency, consumer, dev_only in dependency_graph.edges
                if consumer in closure and (not dev_only or consumer == gateway)
            }
            if expanded == closure:
                break
            closure = expanded
        self.assertFalse(closure & dependency_graph.opaque_input_consumers)
        patterns = re.findall(r"^      - ([^\n]+)$", self.workflow, re.MULTILINE)
        for directory, owner in dependency_graph.owners.items():
            if owner in closure:
                self.assertIn(directory + "/**", patterns, owner)
        for path, owner in dependency_graph.external_inputs:
            if owner in closure:
                self.assertTrue(
                    any(matches(path, pattern) for pattern in patterns), path
                )

    def test_transport_command_executes_the_authored_module_with_bound_identity(self):
        block = self.workflow.split("- id: product_gateway_transport_tests", 1)[
            1
        ].split("- id: product_gateway_browser", 1)[0]
        for expected in (
            "RUSTUP_TOOLCHAIN: ${{ env.BACKEND_TOOLCHAIN }}",
            "SOURCE_SHA: ${{ github.event.pull_request.head.sha }}",
            "BASE_SHA: ${{ github.event.pull_request.base.sha }}",
            'TESTED_SHA="$(git rev-parse HEAD)" python3 scripts/hepta_ci_exec.py',
            "HEPTA_CI_LANE: ${{ matrix.lane }}",
            "scripts/hepta_ci_exec.py",
            "--minimum-tests 9",
            "just test --locked -p codex-hepta-native-gateway --lib",
            "test(http_transport::tests::)",
        ):
            self.assertIn(expected, block)
        transport = historical_source(
            "codex-rs/hepta-native-gateway/src/http_transport.rs",
            "6dd6388226a7600fade96fcc916a145fb06cc363",
        )
        self.assertEqual(
            len(re.findall(r"#\[tokio::test(?:\([^\n]*\))?\]", transport)), 9
        )
        self.assertIn(
            "mid_transfer_writer_error_reports_exact_accepted_bytes", transport
        )
        self.assertIn("gateway-transport-${{ matrix.lane }}.json*", self.workflow)

    def test_official_tools_do_not_dirty_the_source_checkout(self):
        self.assertNotIn(".tmp/ui-official-tools-robrix", self.workflow)
        self.assertIn("${{ runner.temp }}/ui-official-tools-robrix", self.workflow)
        self.assertIn("ui-official-tools-v3-runner-temp-", self.workflow)

    def test_gateway_changes_trigger_source_and_merge_evidence(self):
        for path in (
            "codex-rs/hepta-native-gateway/**",
            "codex-rs/Cargo.toml",
            "codex-rs/Cargo.lock",
            "codex-rs/rust-toolchain.toml",
        ):
            self.assertIn("      - " + path, self.workflow)
        self.assertIn("lane: [source-head, base-merge]", self.workflow)


def retained_arm_workflow():
    """Read the retired ARM recipe as exact historical input, not active CI."""
    payload = (
        ROOT
        / "apps/hepta-control-ui/test/fixtures/ui-product-foundation.6e571e5d.yml.txt"
    ).read_bytes()
    if (
        hashlib.sha256(payload).hexdigest()
        != "e74ccda1d922bcc24f306c4094ebf33940203a55b096249d509af44a6908040b"
    ):
        raise AssertionError("retained ARM UI recipe bytes changed")
    return payload.decode("utf-8")


@unittest.skipUnless(os.name == "posix", "local Git history shell integration")
class IndependentUiHistoryFetchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.origin = self.root / "origin"
        self.git(self.root, "init", "-q", "-b", "main", str(self.origin))
        (self.origin / "base.txt").write_text("base\n")
        self.git(self.origin, "add", "base.txt")
        self.git(self.origin, "commit", "-qm", "base")
        self.base = self.git(self.origin, "rev-parse", "HEAD").strip()
        self.git(self.origin, "switch", "-qc", "source")
        (self.origin / "ui.txt").write_text("source\n")
        self.git(self.origin, "add", "ui.txt")
        self.git(self.origin, "commit", "-qm", "source")
        self.source = self.git(self.origin, "rev-parse", "HEAD").strip()
        action = (ROOT / ".github/actions/hepta-synthetic-merge/action.yml").read_text()
        self.script = textwrap.dedent(action.split("run: |\n", 1)[1])

    @staticmethod
    def git(cwd, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=fixture",
                "-c",
                "user.email=fixture@invalid",
                *args,
            ],
            cwd=cwd,
            text=True,
            stderr=subprocess.PIPE,
        )

    def merge_with_depth(self, depth, name, *, prepare_history=False):
        checkout = self.root / name
        depth_args = ["--depth", str(depth)] if depth else []
        self.git(
            self.root,
            "clone",
            "--quiet",
            *depth_args,
            "--branch",
            "source",
            self.origin.as_uri(),
            str(checkout),
        )
        if prepare_history:
            result = self.prepare_history(checkout)
            if result.returncode:
                return checkout, result
        env = dict(
            os.environ,
            BASE_SHA=self.base,
            SOURCE_SHA=self.source,
            PR_NUMBER="1",
            AUTHOR_NAME="fixture",
            AUTHOR_EMAIL="fixture@invalid",
            MESSAGE="fixture merge",
            GITHUB_OUTPUT=str(self.root / f"{name}-outputs"),
        )
        return checkout, subprocess.run(
            ["bash", "-c", self.script],
            cwd=checkout,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_shallow_checkout_cannot_supply_the_immutable_base(self):
        _, result = self.merge_with_depth(1, "shallow")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(self.base, result.stderr)

    def test_product_caller_history_constructs_exact_two_parent_source_tree(self):
        workflow = retained_arm_workflow()
        caller = workflow.split("\n  robrix-host:\n", 1)[1].split(
            "\n  native-presentation:", 1
        )[0]
        history_step = "      - name: Fetch only the immutable PR histories\n"
        self.assertEqual(caller.count(history_step), 1)
        history = caller.split(history_step, 1)[1].split("      - ", 1)[0]
        self.assertIn("        run: python3 scripts/fetch_ui_ci_history.py\n", history)
        self.assertIn(
            "          HEPTA_UI_BASE_SHA: ${{ github.event.pull_request.base.sha }}\n",
            history,
        )
        self.assertIn(
            "          HEPTA_UI_SOURCE_SHA: ${{ github.event.pull_request.head.sha }}\n",
            history,
        )
        checkout = caller.split("- uses: actions/checkout@", 1)[1].split("      - ", 1)[
            0
        ]
        depth = re.search(r"fetch-depth:\s*(\d+)", checkout)
        directory, result = self.merge_with_depth(
            int(depth.group(1)) if depth else 1, "caller", prepare_history=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        merged = self.git(directory, "rev-parse", "HEAD").strip()
        self.assertEqual(
            self.git(directory, "rev-list", "--parents", "-n", "1", "HEAD").strip(),
            f"{merged} {self.base} {self.source}",
        )
        self.assertEqual(
            self.git(directory, "rev-parse", "HEAD^{tree}"),
            self.git(self.origin, "rev-parse", "source^{tree}"),
        )

    def prepare_history(self, checkout, *, token=""):
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/fetch_ui_ci_history.py"),
                "--base",
                self.base,
                "--source",
                self.source,
                "--repository",
                "TrillionniumFoundation/hepta-private-ci",
            ],
            cwd=checkout,
            env={**os.environ, "HEPTA_UI_CHECKOUT_TOKEN": token},
            capture_output=True,
            text=True,
            check=False,
        )

    def source_checkout(self, name):
        checkout = self.root / name
        self.git(
            self.root,
            "clone",
            "--quiet",
            "--depth",
            "1",
            "--branch",
            "source",
            self.origin.as_uri(),
            str(checkout),
        )
        return checkout

    def test_source_head_gets_full_non_parent_base_history_without_checkout_change(
        self,
    ):
        (self.origin / "ui.txt").write_text("source second commit\n")
        self.git(self.origin, "commit", "-qam", "second source")
        self.source = self.git(self.origin, "rev-parse", "HEAD").strip()
        checkout = self.source_checkout("source-head")
        before = (
            self.git(checkout, "rev-parse", "HEAD"),
            self.git(checkout, "rev-parse", "HEAD^{tree}"),
        )
        self.assertNotEqual(
            self.git(self.origin, "rev-parse", "HEAD^").strip(), self.base
        )
        result = self.prepare_history(checkout)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(
            receipt,
            {
                "schema": "hepta.ui-exact-history.v1",
                "base_sha": self.base,
                "source_sha": self.source,
                "source_tree": before[1].strip(),
                "shallow_before": True,
                "shallow_after": False,
                "checkout_unchanged": True,
                "requested_refs": ["refs/hepta-ui-ci/base", "refs/hepta-ui-ci/source"],
            },
        )
        self.assertEqual(
            before,
            (
                self.git(checkout, "rev-parse", "HEAD"),
                self.git(checkout, "rev-parse", "HEAD^{tree}"),
            ),
        )
        self.assertEqual(self.git(checkout, "status", "--porcelain"), "")
        self.assertEqual(
            self.git(checkout, "rev-parse", "--is-shallow-repository").strip(), "false"
        )
        self.assertEqual(self.git(checkout, "rev-list", "--count", "HEAD").strip(), "3")

    def test_divergent_merge_fetches_only_the_two_histories_and_no_unrelated_blob(self):
        common = self.base
        self.git(self.origin, "switch", "-qc", "advanced-base", common)
        (self.origin / "base-only.txt").write_text("advanced base\n")
        self.git(self.origin, "add", "base-only.txt")
        self.git(self.origin, "commit", "-qm", "advance base")
        self.base = self.git(self.origin, "rev-parse", "HEAD").strip()
        self.git(self.origin, "switch", "-qc", "unrelated", common)
        (self.origin / "unrelated-large.bin").write_bytes(os.urandom(2 * 1024 * 1024))
        self.git(self.origin, "add", "unrelated-large.bin")
        self.git(self.origin, "commit", "-qm", "unrelated large object")
        unrelated_commit = self.git(self.origin, "rev-parse", "HEAD").strip()
        unrelated_blob = self.git(
            self.origin, "rev-parse", "HEAD:unrelated-large.bin"
        ).strip()
        self.git(self.origin, "tag", "unrelated-tag")
        self.git(self.origin, "switch", "-q", "source")
        expected_tree = self.git(
            self.origin, "merge-tree", "--write-tree", self.base, self.source
        ).strip()
        directory, result = self.merge_with_depth(
            1, "divergent-merge", prepare_history=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        merged = self.git(directory, "rev-parse", "HEAD").strip()
        self.assertEqual(
            self.git(directory, "rev-list", "--parents", "-n", "1", "HEAD").strip(),
            f"{merged} {self.base} {self.source}",
        )
        self.assertEqual(
            self.git(directory, "rev-parse", "HEAD^{tree}").strip(), expected_tree
        )
        self.assertEqual((directory / "base-only.txt").read_text(), "advanced base\n")
        self.assertEqual((directory / "ui.txt").read_text(), "source\n")
        refs = self.git(directory, "for-each-ref", "--format=%(refname)")
        self.assertNotIn("unrelated", refs)
        for revision in (unrelated_commit, unrelated_blob):
            with self.subTest(revision=revision):
                missing = subprocess.run(
                    ["git", "cat-file", "-e", revision],
                    cwd=directory,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(missing.returncode, 0)
        self.assertEqual(
            self.git(directory, "rev-parse", "--is-shallow-repository").strip(), "false"
        )

    def test_missing_immutable_base_propagates_fetch_failure_without_running_merge(
        self,
    ):
        checkout = self.source_checkout("missing-base")
        self.base = "f" * 40
        result = self.prepare_history(checkout)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not our ref", result.stderr)
        self.assertEqual(self.git(checkout, "rev-parse", "HEAD").strip(), self.source)
        self.assertEqual(self.git(checkout, "status", "--porcelain"), "")

    def test_wrong_source_is_rejected_before_fetch(self):
        checkout = self.source_checkout("wrong-source")
        actual_source = self.source
        self.source = self.base
        result = self.prepare_history(checkout)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("clean exact source checkout", result.stderr)
        self.assertEqual(self.git(checkout, "rev-parse", "HEAD").strip(), actual_source)
        self.assertEqual(
            self.git(checkout, "rev-parse", "--is-shallow-repository").strip(), "true"
        )
        self.assertNotIn(
            "refs/hepta-ui-ci/",
            self.git(checkout, "for-each-ref", "--format=%(refname)"),
        )

    def test_authentication_refuses_an_unexpected_origin_without_exposing_the_token(
        self,
    ):
        checkout = self.source_checkout("unexpected-auth-origin")
        token = "ui-fixture-token-must-not-appear"
        result = self.prepare_history(checkout, token=token)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exact GitHub origin", result.stderr)
        self.assertNotIn(token, result.stdout + result.stderr)
        self.assertEqual(
            self.git(checkout, "rev-parse", "--is-shallow-repository").strip(), "true"
        )
        self.assertNotIn(
            "extraheader", self.git(checkout, "config", "--local", "--list").lower()
        )


# Preserve the later source recipe against its exact retained inputs.
class RetainedSourceGatewayWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = retained_arm_workflow()

    def test_actual_entry_runs_between_default_and_fixture_renderers(self):
        steps = [
            "- id: default_browser",
            "- id: product_gateway_build",
            "- id: product_gateway_transport_tests",
            "- id: product_gateway_browser",
            "- id: fixture_build",
        ]
        positions = [self.workflow.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("--config=playwright.product.config.mjs", self.workflow)
        self.assertIn("product-status-results.json", self.workflow)
        self.assertIn("ui_product_preview.hepta-build.json", self.workflow)

    def test_backend_pin_is_source_bound_and_event_pair_unchanged(self):
        self.assertIn("RUSTUP_TOOLCHAIN: 1.96.0", self.workflow)
        self.assertIn(
            'BACKEND_TOOLCHAIN="$(python3 apps/hepta-control-ui/tools/build-product-preview.py --print-toolchain)"',
            self.workflow,
        )
        self.assertIn(
            'rustup toolchain install "$BACKEND_TOOLCHAIN" --profile minimal',
            self.workflow,
        )
        self.assertNotRegex(self.workflow, r'echo "RUSTUP_TOOLCHAIN=.*>>')
        self.assertIn(
            "base-sha: ${{ github.event.pull_request.base.sha }}", self.workflow
        )
        self.assertIn(
            "source-sha: ${{ github.event.pull_request.head.sha }}", self.workflow
        )
        self.assertIn("contents: read", self.workflow)
        self.assertNotIn("contents: write", self.workflow)

    def test_gateway_dependency_closure_and_embedded_inputs_have_triggers(self):
        from hepta_ci_dependencies import graph, matches

        revision = "0f95d3bfce3ff98a6b70fd4854f0fee9b4180cc2"
        dependency_graph = graph(ROOT, revision)
        self.assertFalse(dependency_graph.conservative)
        gateway = "codex-hepta-native-gateway"
        closure = {gateway}
        while True:
            expanded = closure | {
                dependency
                for dependency, consumer, dev_only in dependency_graph.edges
                if consumer in closure and (not dev_only or consumer == gateway)
            }
            if expanded == closure:
                break
            closure = expanded
        self.assertFalse(closure & dependency_graph.opaque_input_consumers)
        patterns = re.findall(r"^      - ([^\n]+)$", self.workflow, re.MULTILINE)
        for directory, owner in dependency_graph.owners.items():
            if owner in closure:
                self.assertIn(directory + "/**", patterns, owner)
        for path, owner in dependency_graph.external_inputs:
            if owner in closure:
                self.assertTrue(
                    any(matches(path, pattern) for pattern in patterns), path
                )

    def test_transport_command_executes_the_authored_module_with_bound_identity(self):
        block = self.workflow.split("- id: product_gateway_transport_tests", 1)[
            1
        ].split("- id: product_gateway_browser", 1)[0]
        for expected in (
            "RUSTUP_TOOLCHAIN: ${{ env.BACKEND_TOOLCHAIN }}",
            "SOURCE_SHA: ${{ github.event.pull_request.head.sha }}",
            "BASE_SHA: ${{ github.event.pull_request.base.sha }}",
            'TESTED_SHA="$(git rev-parse HEAD)" python3 scripts/hepta_ci_exec.py',
            "HEPTA_CI_LANE: ${{ matrix.lane }}",
            "scripts/hepta_ci_exec.py",
            "--minimum-tests 9",
            "just test --locked -p codex-hepta-native-gateway --lib",
            "test(http_transport::tests::)",
        ):
            self.assertIn(expected, block)
        transport = historical_source(
            "codex-rs/hepta-native-gateway/src/http_transport.rs",
            "6dd6388226a7600fade96fcc916a145fb06cc363",
            revision="0f95d3bfce3ff98a6b70fd4854f0fee9b4180cc2",
        )
        self.assertEqual(
            len(re.findall(r"#\[tokio::test(?:\([^\n]*\))?\]", transport)), 9
        )
        self.assertIn(
            "mid_transfer_writer_error_reports_exact_accepted_bytes", transport
        )
        self.assertIn("gateway-transport-${{ matrix.lane }}.json*", self.workflow)

    def test_official_tools_do_not_dirty_the_source_checkout(self):
        self.assertNotIn(".tmp/ui-official-tools-robrix", self.workflow)
        self.assertIn("${{ runner.temp }}/ui-official-tools-robrix", self.workflow)
        self.assertIn("ui-official-tools-v3-runner-temp-", self.workflow)

    def test_gateway_changes_trigger_source_and_merge_evidence(self):
        for path in (
            "codex-rs/hepta-native-gateway/**",
            "codex-rs/Cargo.toml",
            "codex-rs/Cargo.lock",
            "codex-rs/rust-toolchain.toml",
        ):
            self.assertIn("      - " + path, self.workflow)
        self.assertIn("lane: [source-head, base-merge]", self.workflow)


# Current historical recipes remain unchanged. These additional classes inspect
# the active Source16d workflow and retain its original independent assertions.


@unittest.skipUnless(os.name == "posix", "Ubuntu workflow shell integration")
class Source16dProductUiMergeCheckoutTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.origin = self.root / "origin"
        self.git(self.root, "init", "-q", "-b", "main", str(self.origin))
        (self.origin / "base.txt").write_text("base\n")
        self.git(self.origin, "add", "base.txt")
        self.git(self.origin, "commit", "-qm", "base")
        self.base = self.git(self.origin, "rev-parse", "HEAD").strip()
        self.git(self.origin, "switch", "-qc", "source")
        (self.origin / "ui.txt").write_text("source\n")
        self.git(self.origin, "add", "ui.txt")
        self.git(self.origin, "commit", "-qm", "source")
        self.source = self.git(self.origin, "rev-parse", "HEAD").strip()
        action = (ROOT / ".github/actions/hepta-synthetic-merge/action.yml").read_text()
        self.script = textwrap.dedent(action.split("run: |\n", 1)[1])

    @staticmethod
    def git(cwd, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=fixture",
                "-c",
                "user.email=fixture@invalid",
                *args,
            ],
            cwd=cwd,
            text=True,
            stderr=subprocess.PIPE,
        )

    def merge_with_depth(self, depth, name):
        checkout = self.root / name
        depth_args = ["--depth", str(depth)] if depth else []
        self.git(
            self.root,
            "clone",
            "--quiet",
            *depth_args,
            "--branch",
            "source",
            self.origin.as_uri(),
            str(checkout),
        )
        env = dict(
            os.environ,
            BASE_SHA=self.base,
            SOURCE_SHA=self.source,
            PR_NUMBER="1",
            AUTHOR_NAME="fixture",
            AUTHOR_EMAIL="fixture@invalid",
            MESSAGE="fixture merge",
            GITHUB_OUTPUT=str(self.root / f"{name}-outputs"),
        )
        return checkout, subprocess.run(
            ["bash", "-c", self.script],
            cwd=checkout,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_shallow_checkout_cannot_supply_the_immutable_base(self):
        _, result = self.merge_with_depth(1, "shallow")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(self.base, result.stderr)

    def test_product_caller_history_constructs_exact_two_parent_source_tree(self):
        workflow = (ROOT / ".github/workflows/ui-product-foundation.yml").read_text()
        checkout = workflow.split("- uses: actions/checkout@", 1)[1].split(
            "      - ", 1
        )[0]
        depth = re.search(r"fetch-depth:\s*(\d+)", checkout)
        directory, result = self.merge_with_depth(
            int(depth.group(1)) if depth else 1, "caller"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        merged = self.git(directory, "rev-parse", "HEAD").strip()
        self.assertEqual(
            self.git(directory, "rev-list", "--parents", "-n", "1", "HEAD").strip(),
            f"{merged} {self.base} {self.source}",
        )
        self.assertEqual(
            self.git(directory, "rev-parse", "HEAD^{tree}"),
            self.git(self.origin, "rev-parse", "source^{tree}"),
        )


class Source16dProductGatewayWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = (
            ROOT / ".github/workflows/ui-product-foundation.yml"
        ).read_text()

    def test_actual_entry_runs_between_default_and_fixture_renderers(self):
        steps = [
            "- id: default_browser",
            "- id: product_gateway_build",
            "- id: product_gateway_transport_tests",
            "- id: product_gateway_browser",
            "- id: fixture_build",
        ]
        positions = [self.workflow.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("--config=playwright.product.config.mjs", self.workflow)
        self.assertIn("product-status-results.json", self.workflow)
        self.assertIn("ui_product_preview.hepta-build.json", self.workflow)

    def test_backend_pin_is_source_bound_and_event_pair_unchanged(self):
        self.assertIn("RUSTUP_TOOLCHAIN: 1.99.0", self.workflow)
        self.assertIn(
            'BACKEND_TOOLCHAIN="$(python3 apps/hepta-control-ui/tools/build-product-preview.py --print-toolchain)"',
            self.workflow,
        )
        self.assertIn(
            'rustup toolchain install "$BACKEND_TOOLCHAIN" --profile minimal',
            self.workflow,
        )
        self.assertNotRegex(self.workflow, r'echo "RUSTUP_TOOLCHAIN=.*>>')
        self.assertIn(
            "base-sha: ${{ github.event.pull_request.base.sha }}", self.workflow
        )
        self.assertIn(
            "source-sha: ${{ github.event.pull_request.head.sha }}", self.workflow
        )
        self.assertIn("contents: read", self.workflow)
        self.assertNotIn("contents: write", self.workflow)

    def test_gateway_dependency_closure_and_embedded_inputs_have_triggers(self):
        from hepta_ci_dependencies import graph, matches

        revision = subprocess.check_output(
            ["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        dependency_graph = graph(ROOT, revision)
        self.assertFalse(dependency_graph.conservative)
        gateway = "codex-hepta-native-gateway"
        closure = {gateway}
        while True:
            expanded = closure | {
                dependency
                for dependency, consumer, dev_only in dependency_graph.edges
                if consumer in closure and (not dev_only or consumer == gateway)
            }
            if expanded == closure:
                break
            closure = expanded
        self.assertFalse(closure & dependency_graph.opaque_input_consumers)
        patterns = re.findall(r"^      - ([^\n]+)$", self.workflow, re.MULTILINE)
        for directory, owner in dependency_graph.owners.items():
            if owner in closure:
                self.assertIn(directory + "/**", patterns, owner)
        for path, owner in dependency_graph.external_inputs:
            if owner in closure:
                self.assertTrue(
                    any(matches(path, pattern) for pattern in patterns), path
                )

    def test_transport_command_executes_the_authored_module_with_bound_identity(self):
        block = self.workflow.split("- id: product_gateway_transport_tests", 1)[
            1
        ].split("- id: product_gateway_browser", 1)[0]
        for expected in (
            "RUSTUP_TOOLCHAIN: ${{ env.BACKEND_TOOLCHAIN }}",
            "SOURCE_SHA: ${{ github.event.pull_request.head.sha }}",
            "BASE_SHA: ${{ github.event.pull_request.base.sha }}",
            'TESTED_SHA="$(git rev-parse HEAD)" python3 scripts/hepta_ci_exec.py',
            "HEPTA_CI_LANE: ${{ matrix.lane }}",
            "scripts/hepta_ci_exec.py",
            "--minimum-tests 9",
            "just test --locked -p codex-hepta-native-gateway --lib",
            "test(http_transport::tests::)",
        ):
            self.assertIn(expected, block)
        transport = (
            ROOT / "codex-rs/hepta-native-gateway/src/http_transport.rs"
        ).read_text()
        self.assertEqual(
            len(re.findall(r"#\[tokio::test(?:\([^\n]*\))?\]", transport)), 9
        )
        self.assertIn(
            "mid_transfer_writer_error_reports_exact_accepted_bytes", transport
        )
        self.assertIn("gateway-transport-${{ matrix.lane }}.json*", self.workflow)

    def test_official_tools_do_not_dirty_the_source_checkout(self):
        self.assertNotIn(".tmp/ui-official-tools-robrix", self.workflow)
        self.assertIn("${{ runner.temp }}/ui-official-tools-robrix", self.workflow)
        self.assertIn("ui-official-tools-v3-runner-temp-", self.workflow)

    def test_gateway_changes_trigger_source_and_merge_evidence(self):
        for path in (
            "codex-rs/hepta-native-gateway/**",
            "codex-rs/Cargo.toml",
            "codex-rs/Cargo.lock",
            "codex-rs/rust-toolchain.toml",
        ):
            self.assertIn("      - " + path, self.workflow)
        self.assertIn("lane: [source-head, base-merge]", self.workflow)


@unittest.skipUnless(os.name == "posix", "Ubuntu workflow shell integration")
class Source16dNativePresentationTargetEnvironmentTests(unittest.TestCase):
    def setUp(self):
        workflow = (ROOT / ".github/workflows/ui-product-foundation.yml").read_text()
        self.job = workflow.split("\n  native-presentation:\n", 1)[1].split(
            "\n  ui-bazel-lock-generation:\n", 1
        )[0]

    def test_job_environment_uses_only_contexts_available_before_runner_start(self):
        environment = self.job.split("    env:\n", 1)[1].split("    steps:\n", 1)[0]
        self.assertNotRegex(environment, r"\$\{\{\s*runner(?:\.|\[)")

    def test_actual_binding_step_exports_the_same_target_outside_the_checkout(self):
        step = self.job.split(
            "- name: Bind source before installing native inputs\n", 1
        )[1].split("      - name:", 1)[0]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory(prefix="native target env ") as directory:
            root = Path(directory)
            checkout = root / "checkout"
            git = Source16dProductUiMergeCheckoutTests.git
            git(root, "init", "-q", "-b", "main", str(checkout))
            lock = checkout / "apps/hepta-control-ui/rust/Cargo.lock"
            lock.parent.mkdir(parents=True)
            lock.write_text("immutable fixture lock\n")
            git(checkout, "add", ".")
            git(checkout, "commit", "-qm", "fixture")
            runner = root / "runner temp"
            runner.mkdir()
            github_env = root / "github env"
            env = dict(os.environ, RUNNER_TEMP=str(runner), GITHUB_ENV=str(github_env))
            env.pop("CARGO_TARGET_DIR", None)
            result = subprocess.run(
                ["bash", "-c", script],
                cwd=checkout,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(github_env.is_file(), "binding step must export the target")
            entries = [
                line.partition("=") for line in github_env.read_text().splitlines()
            ]
            targets = [
                value
                for name, separator, value in entries
                if name == "CARGO_TARGET_DIR" and separator
            ]
            self.assertEqual(targets, [str(runner / "native-presentation-target")])
            self.assertEqual(git(checkout, "status", "--porcelain").strip(), "")
            evidence = runner / "native-presentation-evidence"
            self.assertEqual(
                (evidence / "tested-head.txt").read_text().strip(),
                git(checkout, "rev-parse", "HEAD").strip(),
            )
            self.assertEqual(
                (evidence / "tested-tree.txt").read_text().strip(),
                git(checkout, "rev-parse", "HEAD^{tree}").strip(),
            )
            self.assertEqual(
                (evidence / "original-lock.sha256").read_text().split()[0],
                hashlib.sha256(lock.read_bytes()).hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
