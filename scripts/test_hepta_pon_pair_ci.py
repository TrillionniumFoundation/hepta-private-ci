"""Real Git and gate regressions for paired CI, without Chain/provider execution."""

import copy
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import hepta_pon_pair_ci as pair_ci
from scripts.hepta_ci_scope import select

ROOT = Path(__file__).resolve().parents[1]


class SourceIdentityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.outer = Path(temporary.name)
        self.hepta = self.outer / "hepta"
        self.chain = self.outer / "chain"
        self.hepta_values = self.repository(self.hepta)
        self.chain_values = self.repository(self.chain)
        self.selected = dict(
            cohort="context",
            lane="base-merge",
            chain_source=self.chain_values["source"],
            chain_tested=self.chain_values["merge"],
        )
        self.environment = {
            "SOURCE_SHA": self.hepta_values["source"],
            "BASE_SHA": self.hepta_values["base"],
            "TESTED_SHA": self.hepta_values["merge"],
        }
        self.pins = {
            self.chain_values["source"]: (
                self.command(
                    self.chain, "rev-parse", self.chain_values["source"] + "^{tree}"
                ),
                [self.chain_values["initial"]],
            ),
            self.chain_values["merge"]: (
                self.chain_values["tree"],
                [self.chain_values["base"], self.chain_values["source"]],
            ),
        }
        for mock in (
            patch.object(pair_ci, "PINS", self.pins),
            patch.object(pair_ci, "CHAIN_BASE", self.chain_values["base"]),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def command(self, root, *args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()

    def repository(self, root):
        root.mkdir()
        self.command(root, "init", "-q")
        self.command(root, "config", "user.name", "Paired CI fixture")
        self.command(root, "config", "user.email", "fixture@example.invalid")
        (root / "original").write_text("base\n")
        self.command(root, "add", ".")
        self.command(root, "commit", "-qm", "initial")
        initial = self.command(root, "rev-parse", "HEAD")
        (root / "source").write_text("source\n")
        self.command(root, "add", ".")
        self.command(root, "commit", "-qm", "source")
        source = self.command(root, "rev-parse", "HEAD")
        self.command(root, "checkout", "-q", "--detach", initial)
        (root / "main").write_text("main\n")
        self.command(root, "add", ".")
        self.command(root, "commit", "-qm", "base")
        base = self.command(root, "rev-parse", "HEAD")
        tree = self.command(root, "merge-tree", "--write-tree", base, source)
        merge = self.command(
            root, "commit-tree", tree, "-p", base, "-p", source, "-m", "candidate"
        )
        self.command(root, "checkout", "-q", "--detach", merge)
        return dict(initial=initial, source=source, base=base, tree=tree, merge=merge)

    def verify(self):
        return pair_ci.sources(self.hepta, self.chain, self.selected, self.environment)

    def test_actual_two_repository_merge_tuples_are_accepted(self):
        self.assertEqual(
            self.verify()["chain"]["parents"],
            [self.chain_values["base"], self.chain_values["source"]],
        )
        self.selected["lane"] = "source-head"
        for root, values in (
            (self.hepta, self.hepta_values),
            (self.chain, self.chain_values),
        ):
            self.command(root, "checkout", "-q", "--detach", values["source"])
        self.selected["chain_tested"] = self.chain_values["source"]
        self.environment["TESTED_SHA"] = self.hepta_values["source"]
        self.assertEqual(self.verify()["hepta"]["commit"], self.hepta_values["source"])

    def test_dirty_bytes_in_either_source_are_rejected(self):
        for root in (self.hepta, self.chain):
            with self.subTest(root=root):
                (root / "original").write_text("changed\n")
                with self.assertRaisesRegex(ValueError, "dirty"):
                    self.verify()
                self.command(root, "checkout", "--", "original")

    def test_ordered_parent_and_recomputed_tree_rejections(self):
        values = self.hepta_values
        for tree, parents in (
            (values["tree"], [values["source"], values["base"]]),
            (
                self.command(self.hepta, "rev-parse", values["source"] + "^{tree}"),
                [values["base"], values["source"]],
            ),
        ):
            commit = self.command(
                self.hepta,
                "commit-tree",
                tree,
                "-p",
                parents[0],
                "-p",
                parents[1],
                "-m",
                "invalid candidate",
            )
            self.command(self.hepta, "checkout", "-q", "--detach", commit)
            self.environment["TESTED_SHA"] = commit
            with self.assertRaises(ValueError):
                self.verify()

    def test_chain_parent_metadata_does_not_replace_merge_tree_verification(self):
        values = self.chain_values
        wrong_tree = self.command(self.chain, "rev-parse", values["source"] + "^{tree}")
        wrong = self.command(
            self.chain,
            "commit-tree",
            wrong_tree,
            "-p",
            values["base"],
            "-p",
            values["source"],
            "-m",
            "wrong tree",
        )
        self.pins[wrong] = (wrong_tree, [values["base"], values["source"]])
        self.command(self.chain, "checkout", "-q", "--detach", wrong)
        self.selected["chain_tested"] = wrong
        with self.assertRaisesRegex(ValueError, "Chain merge tree"):
            self.verify()

    def test_environment_cannot_redirect_git_to_another_checkout(self):
        with patch.dict(os.environ, {"GIT_DIR": str(self.hepta / ".git")}):
            with self.assertRaisesRegex(ValueError, "overrides"):
                self.verify()

    def test_shallow_checkout_records_raw_commit_parents(self):
        shallow = self.outer / "shallow"
        self.command(
            self.hepta,
            "clone",
            "--quiet",
            "--no-local",
            "--depth=1",
            self.hepta.as_uri(),
            str(shallow),
        )
        self.assertEqual(
            self.command(shallow, "rev-parse", "--is-shallow-repository"), "true"
        )
        self.assertEqual(self.command(shallow, "show", "-s", "--format=%P", "HEAD"), "")
        self.assertEqual(
            pair_ci.identity(shallow, self.hepta_values["merge"])["parents"],
            [self.hepta_values["base"], self.hepta_values["source"]],
        )

    def source_checkout(self):
        self.command(self.hepta, "branch", "pair-source", self.hepta_values["source"])
        self.command(self.hepta, "branch", "pair-base", self.hepta_values["base"])
        self.command(self.hepta, "branch", "archive-only", self.hepta_values["merge"])
        self.command(self.hepta, "tag", "archive-tag", self.hepta_values["merge"])
        checkout = self.outer / "source-checkout"
        self.command(
            self.hepta,
            "clone",
            "--quiet",
            "--no-tags",
            "--depth=1",
            "--branch",
            "pair-source",
            self.hepta.as_uri(),
            str(checkout),
        )
        self.command(checkout, "config", "maintenance.auto", "false")
        return checkout

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_freeze_current_base_and_exact_history_preserve_source_without_archives(
        self,
    ):
        checkout = self.source_checkout()
        environment = dict(
            EVENT_NAME="pull_request",
            BASE_REF="pair-base",
            SOURCE_SHA=self.hepta_values["source"],
            BASE_SHA=self.hepta_values["initial"],
        )
        frozen = pair_ci.freeze_source(checkout, environment)
        self.assertEqual(
            frozen,
            {
                "source": self.hepta_values["source"],
                "base": self.hepta_values["base"],
            },
        )
        self.assertEqual(self.command(checkout, "rev-parse", "HEAD"), frozen["source"])
        self.assertEqual(
            self.command(checkout, "rev-parse", "--is-shallow-repository"), "true"
        )
        pair_ci.hepta_ci_history.prepare(
            checkout,
            [frozen["source"], frozen["base"]],
            full_history=True,
            with_blobs=True,
        )
        self.command(checkout, "remote", "remove", "origin")
        self.assertEqual(
            self.command(
                checkout, "merge-tree", "--write-tree", frozen["base"], frozen["source"]
            ),
            self.hepta_values["tree"],
        )
        self.assertEqual(self.command(checkout, "tag"), "")
        self.assertNotIn(
            "archive-only",
            self.command(checkout, "for-each-ref", "--format=%(refname)"),
        )
        self.assertEqual(
            pair_ci.identity(checkout, frozen["source"])["commit"], frozen["source"]
        )

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_freeze_rejects_missing_ref_or_exact_base_without_replacing_source(self):
        checkout = self.source_checkout()
        for environment in (
            dict(
                EVENT_NAME="pull_request",
                BASE_REF="absent",
                SOURCE_SHA=self.hepta_values["source"],
            ),
            dict(
                EVENT_NAME="push",
                BASE_SHA="a" * 40,
                SOURCE_SHA=self.hepta_values["source"],
            ),
        ):
            with self.subTest(environment=environment):
                with self.assertRaises(subprocess.CalledProcessError):
                    pair_ci.freeze_source(checkout, environment)
                self.assertEqual(
                    pair_ci.identity(checkout, self.hepta_values["source"])["commit"],
                    self.hepta_values["source"],
                )


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.selected = pair_ci.pair("delivery", "source-head")
        self.binary = {"sha256": "f" * 64}

    def test_plan_cli_emits_only_closed_exact_history_inputs(self):
        for cohort in ("delivery", "context", "environment"):
            for lane in ("source-head", "base-merge"):
                with self.subTest(cohort=cohort, lane=lane):
                    output = self.root / (cohort + "-" + lane)
                    subprocess.run(
                        [
                            os.sys.executable,
                            str(ROOT / "scripts/hepta_pon_pair_ci.py"),
                            "plan",
                            "--cohort",
                            cohort,
                            "--github-output",
                            str(output),
                        ],
                        env=dict(os.environ, HEPTA_CI_LANE=lane),
                        check=True,
                        stdout=subprocess.DEVNULL,
                    )
                    values = dict(
                        line.split("=", 1) for line in output.read_text().splitlines()
                    )
                    selected = pair_ci.pair(cohort, lane)
                    self.assertEqual(values["chain_sha"], selected["chain_tested"])
                    self.assertEqual(values["chain_source"], selected["chain_source"])
                    expected_base = (
                        pair_ci.CHAIN_BASE
                        if cohort != "delivery" and lane == "base-merge"
                        else selected["chain_source"]
                    )
                    self.assertEqual(values["chain_base"], expected_base)

    def receipt(self, text, passed):
        log = self.root / "fixture.log"
        log.write_text(text)
        return {
            "status": "passed",
            "exit_code": 0,
            "observed_passed_tests": passed,
            "observed_failed_tests": 0,
            "log_file": log.name,
            "log_sha256": pair_ci.digest(log),
        }

    def rows(self):
        observation = dict(
            local_target_only=True,
            global_absence_authority=False,
            confirmation_authority=False,
            finality_authority=False,
            execution_authority=False,
        )
        return [
            dict(
                chain_source=self.selected["chain_tested"],
                binary_sha256=self.binary["sha256"],
                backend=backend,
                lost_ack_reconciled=True,
                terminal_ack_preserved_after_reorg=True,
                actual_model_installation_verified=False,
                independent_operators=False,
                production_activation=False,
                included=observation,
                confirmed=observation,
                orphaned=observation,
            )
            for backend in ("legacy-v2", "authenticated-v1")
        ]

    def parse(self, rows):
        receipt = self.receipt(
            "".join("PON_EXACT_PAIR " + json.dumps(row) + "\n" for row in rows), 1
        )
        return pair_ci.pair_records(
            receipt, self.root, "PON_EXACT_PAIR", self.selected, self.binary
        )

    def test_both_backend_records_bind_the_actual_tuple(self):
        rows = self.rows()
        self.assertEqual(self.parse(rows), rows)
        for mutate in (
            lambda values: values.pop(),
            lambda values: values[1].update(backend="legacy-v2"),
            lambda values: values[0].update(chain_source=pair_ci.CONTEXT),
            lambda values: values[0].update(binary_sha256="0" * 64),
            lambda values: values[0].update(production_activation=True),
            lambda values: values[0].pop("confirmed"),
        ):
            changed = copy.deepcopy(rows)
            mutate(changed)
            with self.assertRaises(ValueError):
                self.parse(changed)

    def test_missing_failed_skipped_and_tampered_output_grants_no_credit(self):
        rows = self.rows()
        text = "".join("PON_EXACT_PAIR " + json.dumps(row) + "\n" for row in rows)
        for changes in (
            {"status": "running"},
            {"status": "failed"},
            {"observed_passed_tests": 0},
            {"observed_failed_tests": 1},
            {"log_sha256": "0" * 64},
        ):
            receipt = self.receipt(text, 1) | changes
            with self.assertRaises(ValueError):
                pair_ci.pair_records(
                    receipt, self.root, "PON_EXACT_PAIR", self.selected, self.binary
                )

    def test_current_owner_requires_recovery_receipts_and_keeps_startup_unqualified(
        self,
    ):
        rows = self.rows()
        for row in rows:
            row.update(
                signed_current_owner_dispatch=True,
                private_store_reopened=True,
                actual_control_rpc=True,
                terminal_receipt_unchanged=True,
                execution_lease_not_restored=True,
                app_server_startup_qualified=False,
            )
        text = "".join(
            "PON_NATIVE_OWNER_PAIR " + json.dumps(row) + "\n" for row in rows
        )
        self.assertEqual(
            pair_ci.pair_records(
                self.receipt(text, 1),
                self.root,
                "PON_NATIVE_OWNER_PAIR",
                self.selected,
                self.binary,
            ),
            rows,
        )
        for field in (
            "signed_current_owner_dispatch",
            "private_store_reopened",
            "actual_control_rpc",
            "terminal_receipt_unchanged",
            "execution_lease_not_restored",
            "app_server_startup_qualified",
        ):
            changed = copy.deepcopy(rows)
            del changed[0][field]
            text = "".join(
                "PON_NATIVE_OWNER_PAIR " + json.dumps(row) + "\n" for row in changed
            )
            with self.assertRaises(ValueError):
                pair_ci.pair_records(
                    self.receipt(text, 1),
                    self.root,
                    "PON_NATIVE_OWNER_PAIR",
                    self.selected,
                    self.binary,
                )

    def test_growth_requires_exact_successful_names_for_each_source(self):
        for cohort in ("delivery", "context", "environment"):
            selected = pair_ci.pair(cohort, "source-head")
            names = pair_ci.growth_names(selected)
            # Captured Delivery libtest names, then the two additional tests
            # declared under the same authenticated_migration module in all
            # four later pinned sources. Do not generate the positive log from
            # the production name builder: that would hide a wrong owner path.
            text = (
                "test store::authenticated_migration::growth_reservation_io::tests::readback_is_bounded_and_rejects_symlink_fifo_alias_and_permissions ... ok\n"
                "test store::authenticated_migration::growth_reservation_io::tests::late_path_policy_and_object_changes_cannot_pass_readback ... ok\n"
            )
            if cohort != "delivery":
                text += (
                    "test store::authenticated_migration::growth_reservation_io::tests::late_ancestor_symlink_cannot_preserve_path_acceptance ... ok\n"
                    "test store::authenticated_migration::growth_reservation_io::tests::special_permission_bits_refuse_at_open_and_final_readback ... ok\n"
                )
            receipt = self.receipt(text, len(names))
            self.assertEqual(
                pair_ci.growth_records(receipt, self.root, selected), names
            )
            for wrong in (
                text.replace(names[0], "unrelated"),
                text.replace(" ... ok", " ... ignored", 1),
            ):
                receipt = self.receipt(wrong, len(names))
                with self.assertRaises(ValueError):
                    pair_ci.growth_records(receipt, self.root, selected)

    def test_native_executable_binding_rejects_wrong_architecture_and_links(self):
        binary = self.root / "binary"
        binary.write_bytes(b"\x7fELF\x02\x01" + b"\0" * 12 + (62).to_bytes(2, "little"))
        binary.chmod(0o700)
        self.assertEqual(
            pair_ci.native_binary(binary, "x86_64")["sha256"], pair_ci.digest(binary)
        )
        with self.assertRaises(ValueError):
            pair_ci.native_binary(binary, "aarch64")
        link = self.root / "link"
        link.symlink_to(binary)
        with self.assertRaises(ValueError):
            pair_ci.native_binary(link, "x86_64")


class AggregateGateTests(unittest.TestCase):
    def test_scope_retains_pon_owners_and_shared_inputs_without_selecting_prose(self):
        for path in (
            "codex-rs/hepta-agentd/src/state_control.rs",
            "codex-rs/hepta-agent-protocol/src/automation_pon_packet.rs",
            "codex-rs/hepta-fleet/src/authority_port.rs",
            "codex-rs/hepta-automation/src/authorized_effect.rs",
            "codex-rs/Cargo.lock",
            ".github/workflows/hepta-pon-native-pair.yml",
            "scripts/hepta_pon_pair_ci.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(select([path])["pon_pair"])
        self.assertFalse(select(["docs/modules/MODULE_DOCS.json"])["pon_pair"])
        self.assertFalse(
            select(["codex-rs/hepta-neuron/src/model_worker.rs"])["pon_pair"]
        )

    def test_actual_required_shell_rejects_applicable_missing_or_failed_pair(self):
        text = (ROOT / ".github/workflows/blocking-ci.yml").read_text()
        required = text.split("\n  required:\n", 1)[1]
        names = re.findall(r"^      - ([a-z][a-z0-9-]*)$", required, re.M)
        self.assertIn("pon-native-pair", names)
        shell = required.split("        run: |\n", 1)[1]
        shell = "\n".join(
            line[10:] if line.startswith("          ") else line
            for line in shell.splitlines()
        )
        for flag, result, passes in (
            ("true", "success", True),
            ("false", "skipped", True),
            ("true", "skipped", False),
            ("true", "failure", False),
            ("false", "failure", False),
            ("true", "cancelled", False),
            ("false", "cancelled", False),
            ("", "skipped", False),
        ):
            needs = {name: {"result": "success"} for name in names}
            needs["pon-native-pair"]["result"] = result
            env = dict(os.environ)
            env.update({name.upper(): "true" for name in select([])})
            env.update(
                NEEDS=json.dumps(needs),
                NATIVE="true",
                FULL_REPO="true",
                PON_PAIR=flag,
                LEARNING="true",
            )
            completed = subprocess.run(
                ["bash", "-c", shell],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(
                completed.returncode == 0,
                passes,
                (flag, result, completed.stdout, completed.stderr),
            )


if __name__ == "__main__":
    unittest.main()
