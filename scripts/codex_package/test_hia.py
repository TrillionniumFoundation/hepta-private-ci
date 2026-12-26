"""Exercise qualified-artifact selection and the actual canonical package writer."""

import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codex_package import cli
from codex_package import hia
from codex_package.targets import PACKAGE_VARIANTS
from codex_package.targets import TARGET_SPECS


class QualifiedHiaPackageTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="hia-package-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "source"
        (self.repo / "hia").mkdir(parents=True)
        # Match the production checkout while retaining real untracked-source checks.
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        for name in (
            "runtime_test_support.py",
            "hepta_cli_support.py",
            "hepta_cli_probe.py",
        ):
            shutil.copyfile(hia.REPO_ROOT / "hia" / name, self.repo / "hia" / name)
        (self.repo / "hia/validate.py").write_text("# validation driver fixture\n")
        self.toolchain = {"revision": "a" * 40, "target": hia.TARGET}
        (self.repo / "hia/toolchain.json").write_text(json.dumps(self.toolchain))
        subprocess.run(["git", "init", "--quiet", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(self.repo),
                "-c",
                "user.name=Package test",
                "-c",
                "user.email=package-test@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "source fixture",
            ],
            check=True,
        )
        self.patcher = patch.object(hia, "REPO_ROOT", self.repo)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        # These tests isolate package staging from the full owner evidence suite.
        # test_validation_matrix.py exercises the real authoritative report gate.
        admission = patch.object(hia, "admit_complete_report")
        self.admission = admission.start()
        self.addCleanup(admission.stop)
        self.spec = TARGET_SPECS[hia.TARGET]
        self.variant = PACKAGE_VARIANTS["codex"]
        self.output = self.root / "qualification"
        self.summary_path = self.output / "summary.json"
        self.source = hia.source_state()
        self.summary = self.write_summary("native")

    def write_summary(self, mode: str, variant: str = "codex") -> dict:
        entry = "agentd-codex" if variant == "codex" else "hepta-cli"
        binary = self.output / entry / mode / variant
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.write_text("#!/bin/sh\nprintf 'qualified CLI fixture\\n'\n")
        binary.chmod(0o755)
        policy_artifact = self.output / "retained-policy-input"
        policy_artifact.write_bytes(b"retained compiler artifact fixture")
        receipt = {
            "schema": "codex.hia.agentd-cli-fixture.v1",
            "package": "codex-cli",
            "mode": mode,
            "features": ["hia-native"] if mode == "native" else [],
            "executable": str(binary),
            "sha256": hia.sha256(binary),
            "input_hashes": {
                str(binary): hia.sha256(binary),
                str(policy_artifact): hia.sha256(policy_artifact),
            },
        }
        if mode == "native":
            receipt["native_policy"] = {"passed": True}
        if variant == "hepta":
            receipt.update(
                schema="codex.hia.hepta-entrypoint.v1",
                binary="hepta",
                library_features={
                    name: list(receipt["features"])
                    for name in (
                        "codex_app_server",
                        "codex_hepta_native_gateway",
                        "codex_hepta_runtime",
                        "codex_hepta_types",
                        "codex_hepta_wire",
                    )
                },
            )
        name = f"{mode}-{entry}-" + (
            "policy-admission" if mode == "native" else "build"
        )
        summary = {
            "schema": "codex.hia.validation.v1",
            "status": "passed",
            "consumer_mode": mode,
            "toolchain": self.toolchain,
            "driver": {
                "path": str(self.repo / "hia/validate.py"),
                "sha256": hia.sha256(self.repo / "hia/validate.py"),
            },
            "stages": [
                {"name": "source", "status": "passed", "result": self.source},
                {"name": "raw-abi-fixture", "status": "passed"},
                {"name": name, "status": "passed", "result": receipt},
                {"name": "inputs-unchanged", "status": "passed"},
                {"name": "plan-coverage", "status": "passed"},
            ],
        }
        if variant == "hepta":
            summary["stages"].append(
                {"name": f"{mode}-hepta-cli-runtime", "status": "passed"}
            )
        self.save(summary)
        return summary

    def save(self, summary: dict) -> None:
        self.summary_path.write_text(json.dumps(summary))

    def select(self) -> hia.QualifiedCli:
        return hia.select_qualified_cli(self.summary_path, self.spec, self.variant)

    def test_canonical_builder_packages_exact_cli_and_records_archive_identity(
        self,
    ) -> None:
        helpers = self.root / "helper"
        helpers.write_text("#!/bin/sh\nexit 0\n")
        helpers.chmod(0o755)
        package = self.root / "package"
        archive = self.root / "package.tar.gz"
        arguments = [
            "build_codex_package.py",
            "--target",
            hia.TARGET,
            "--hia-qualification",
            str(self.summary_path),
            "--package-version",
            "0.0.0",
            "--package-dir",
            str(package),
            "--archive-output",
            str(archive),
        ]
        for flag in ("--code-mode-host-bin", "--bwrap-bin", "--rg-bin", "--zsh-bin"):
            arguments.extend([flag, str(helpers)])
        with patch.object(sys, "argv", arguments):
            self.assertEqual(cli.main(), 0)
        self.admission.assert_called_once_with(self.summary_path)
        selected = self.select()
        self.assertEqual(
            (package / "bin/codex").read_bytes(), selected.binary.read_bytes()
        )
        record = json.loads((package / "hia-components.json").read_text())
        self.assertEqual(record["mode"], "native")
        self.assertEqual(record["entrypoint_sha256"], hia.sha256(package / "bin/codex"))
        self.assertEqual(record["source_revision"], self.source["revision"])
        self.assertFalse(record["whole_product_rewritten"])
        with tarfile.open(archive) as bundle:
            self.assertEqual(
                bundle.extractfile("bin/codex").read(), selected.binary.read_bytes()
            )
            self.assertEqual(
                json.load(bundle.extractfile("hia-components.json")), record
            )

    def test_default_reference_keeps_its_actual_feature_mode(self) -> None:
        self.write_summary("default")
        selected = self.select()
        self.assertEqual((selected.mode, selected.receipt["features"]), ("default", []))

    def test_incomplete_report_admission_prevents_packaging(self) -> None:
        self.admission.side_effect = ValueError("missing applicable stages")
        with self.assertRaisesRegex(ValueError, "missing applicable stages"):
            self.select()

    def test_changed_cli_or_retained_policy_artifact_is_rejected(self) -> None:
        for path in (
            self.output / "agentd-codex/native/codex",
            self.output / "retained-policy-input",
        ):
            with self.subTest(path=path):
                self.write_summary("native")
                path.write_bytes(b"changed after qualification")
                with self.assertRaises(ValueError):
                    self.select()

    def test_failed_abi_stage_and_missing_policy_admission_cannot_package(self) -> None:
        self.summary["stages"][1]["status"] = "failed"
        self.save(self.summary)
        with self.assertRaisesRegex(RuntimeError, "failed"):
            self.select()
        self.summary["stages"][1]["status"] = "passed"
        self.summary["stages"][2]["result"].pop("native_policy")
        self.save(self.summary)
        with self.assertRaisesRegex(RuntimeError, "compiler policy"):
            self.select()

    def test_runtime_import_keeps_only_bytecode_out_of_source_status(self) -> None:
        selected = self.select()
        self.assertEqual(hia.source_state(), self.source)
        hia.admit_qualified_cli(selected)
        (self.repo / "hia/untracked.py").write_text(
            "# new source after qualification\n"
        )
        with self.assertRaisesRegex(RuntimeError, "changed while packaging"):
            hia.admit_qualified_cli(selected)
        with self.assertRaisesRegex(RuntimeError, "current clean source"):
            self.select()

    def test_stale_source_or_dirty_checkout_cannot_package(self) -> None:
        driver = self.repo / "hia/validate.py"
        driver.write_text("# changed driver\n")
        with self.assertRaisesRegex(RuntimeError, "current clean source"):
            self.select()
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(self.repo),
                "-c",
                "user.name=Package test",
                "-c",
                "user.email=package-test@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "new source",
            ],
            check=True,
        )
        with self.assertRaisesRegex(RuntimeError, "current clean source"):
            self.select()

    def test_packaging_detects_artifact_or_summary_changes_after_selection(
        self,
    ) -> None:
        selected = self.select()
        package = self.root / "package"
        (package / "bin").mkdir(parents=True)
        (package / "bin/codex").write_bytes(b"a different binary")
        with self.assertRaisesRegex(RuntimeError, "packaged CLI differs"):
            hia.write_package_record(package, selected)
        shutil.copyfile(selected.binary, package / "bin/codex")
        self.summary_path.write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "changed while packaging"):
            hia.write_package_record(package, selected)

    def test_other_target_or_app_server_requires_its_own_qualification(self) -> None:
        for spec, variant in (
            (TARGET_SPECS["x86_64-unknown-linux-musl"], self.variant),
            (self.spec, PACKAGE_VARIANTS["codex-app-server"]),
        ):
            with self.subTest(target=spec.target, variant=variant.name):
                with self.assertRaisesRegex(RuntimeError, "only the GNU Linux"):
                    hia.select_qualified_cli(self.summary_path, spec, variant)

    def test_hepta_package_keeps_its_distinct_executable_and_variant(self) -> None:
        self.variant = PACKAGE_VARIANTS["hepta"]
        self.write_summary("native", "hepta")
        helper = self.root / "helper"
        helper.write_text("#!/bin/sh\nexit 0\n")
        helper.chmod(0o755)
        package = self.root / "hepta-package"
        archive = self.root / "hepta-package.tar.gz"
        arguments = [
            "builder",
            "--target",
            hia.TARGET,
            "--variant",
            "hepta",
            "--hia-qualification",
            str(self.summary_path),
            "--package-version",
            "0.0.0",
            "--package-dir",
            str(package),
            "--archive-output",
            str(archive),
        ]
        for flag in ("--code-mode-host-bin", "--bwrap-bin", "--rg-bin", "--zsh-bin"):
            arguments.extend([flag, str(helper)])
        with patch.object(sys, "argv", arguments):
            self.assertEqual(cli.main(), 0)
        selected = self.select()
        record = json.loads((package / "hia-components.json").read_text())
        self.assertEqual(record["variant"], "hepta")
        self.assertEqual(
            (package / "bin/hepta").read_bytes(), selected.binary.read_bytes()
        )
        self.assertFalse((package / "bin/codex").exists())
        with tarfile.open(archive) as bundle:
            self.assertEqual(
                bundle.extractfile("bin/hepta").read(), selected.binary.read_bytes()
            )
            self.assertEqual(
                json.load(bundle.extractfile("hia-components.json")), record
            )

    def test_codex_qualification_cannot_be_renamed_to_hepta(self) -> None:
        self.variant = PACKAGE_VARIANTS["hepta"]
        with self.assertRaisesRegex(RuntimeError, "admitted production CLI"):
            self.select()
        summary = self.write_summary("default", "hepta")
        summary["stages"] = [
            row
            for row in summary["stages"]
            if row["name"] != "default-hepta-cli-runtime"
        ]
        self.save(summary)
        with self.assertRaisesRegex(RuntimeError, "actual Hepta runtime probe"):
            self.select()

    def test_manual_prebuilt_cannot_override_qualified_entrypoint(self) -> None:
        with patch.object(
            sys,
            "argv",
            [
                "builder",
                "--entrypoint-bin",
                "/unused",
                "--hia-qualification",
                str(self.summary_path),
            ],
        ):
            with (
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                cli.parse_args()


if __name__ == "__main__":
    unittest.main()
