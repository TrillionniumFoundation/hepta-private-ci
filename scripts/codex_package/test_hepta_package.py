#!/usr/bin/env python3

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codex_package.cargo import build_source_binaries
from codex_package.cargo import source_binaries_for_target
from codex_package.cargo import SourceBuildOutputs
from codex_package.cli import parse_args
from codex_package.layout import build_package_dir
from codex_package.layout import validate_package_dir
from codex_package.targets import PACKAGE_VARIANTS
from codex_package.targets import PackageInputs
from codex_package.targets import TARGET_SPECS
from codex_package.targets import TargetSpec


class HeptaPackageTest(unittest.TestCase):
    def test_hepta_source_build_keeps_required_helpers(self) -> None:
        for target, spec in TARGET_SPECS.items():
            with self.subTest(target=target):
                actual = source_binaries_for_target(
                    spec,
                    PACKAGE_VARIANTS["hepta"],
                    build_entrypoint=True,
                    build_code_mode_host=True,
                    build_bwrap=spec.is_linux,
                    build_codex_command_runner=spec.is_windows,
                    build_codex_windows_sandbox_setup=spec.is_windows,
                    build_codex_fs_helper=spec.is_windows,
                )
                expected = ["hepta", "codex-code-mode-host"]
                if spec.is_linux:
                    expected.append("bwrap")
                if spec.is_windows:
                    expected.extend(
                        [
                            "codex-command-runner",
                            "codex-windows-sandbox-setup",
                            "codex-fs-helper",
                        ]
                    )
                self.assertEqual(actual, expected)

    def test_hepta_package_stages_exact_entrypoint_and_resource_bytes(self) -> None:
        # These are inert byte payloads. This checks package layout for each
        # target; it does not execute or qualify a target binary.
        for target, spec in TARGET_SPECS.items():
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                inputs, expected_payloads = package_inputs(root / "inputs", spec)
                package_dir = root / "package"
                package_dir.mkdir()

                build_package_dir(
                    package_dir, "1.2.3", PACKAGE_VARIANTS["hepta"], spec, inputs
                )
                validate_package_dir(
                    package_dir,
                    PACKAGE_VARIANTS["hepta"],
                    spec,
                    include_zsh=inputs.zsh_bin is not None,
                )

                metadata = json.loads(
                    (package_dir / "codex-package.json").read_text(encoding="utf-8")
                )
                self.assertEqual(
                    metadata,
                    {
                        "layoutVersion": 1,
                        "version": "1.2.3",
                        "target": target,
                        "variant": "hepta",
                        "entrypoint": f"bin/hepta{spec.exe_suffix}",
                        "resourcesDir": "codex-resources",
                        "pathDir": "codex-path",
                    },
                )
                actual_payloads = {
                    path.relative_to(package_dir).as_posix(): path.read_bytes()
                    for path in package_dir.rglob("*")
                    if path.is_file() and path.name != "codex-package.json"
                }
                self.assertEqual(actual_payloads, expected_payloads)

    def test_prebuilt_hepta_inputs_do_not_build_or_resolve_downloads(self) -> None:
        for target, spec in TARGET_SPECS.items():
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temp:
                inputs, _ = package_inputs(Path(temp) / "inputs", spec)
                with (
                    patch(
                        "codex_package.cargo.subprocess.run",
                        side_effect=AssertionError(
                            "prebuilt inputs must not run Cargo"
                        ),
                    ) as cargo_run,
                    patch(
                        "codex_package.cargo.resolve_codex_v8_cargo_env",
                        side_effect=AssertionError("prebuilt inputs must not fetch V8"),
                    ) as resolve_v8,
                ):
                    outputs = build_source_binaries(
                        spec,
                        PACKAGE_VARIANTS["hepta"],
                        cargo="cargo-must-not-run",
                        profile="release",
                        entrypoint_bin=inputs.entrypoint_bin,
                        code_mode_host_bin=inputs.code_mode_host_bin,
                        bwrap_bin=inputs.bwrap_bin,
                        codex_command_runner_bin=inputs.codex_command_runner_bin,
                        codex_windows_sandbox_setup_bin=inputs.codex_windows_sandbox_setup_bin,
                        codex_fs_helper_bin=inputs.codex_fs_helper_bin,
                    )

                cargo_run.assert_not_called()
                resolve_v8.assert_not_called()
                self.assertEqual(
                    outputs,
                    SourceBuildOutputs(
                        entrypoint_bin=inputs.entrypoint_bin.resolve(),
                        code_mode_host_bin=inputs.code_mode_host_bin.resolve(),
                        bwrap_bin=inputs.bwrap_bin,
                        codex_command_runner_bin=inputs.codex_command_runner_bin,
                        codex_windows_sandbox_setup_bin=inputs.codex_windows_sandbox_setup_bin,
                        codex_fs_helper_bin=inputs.codex_fs_helper_bin,
                    ),
                )

    def test_cli_preserves_default_and_accepts_each_explicit_variant(self) -> None:
        for variant in (None, "codex", "hepta", "codex-app-server"):
            with self.subTest(variant=variant):
                argv = [
                    "build_codex_package.py",
                    "--target",
                    "x86_64-unknown-linux-gnu",
                ]
                if variant is not None:
                    argv.extend(["--variant", variant])
                with (
                    patch.object(sys, "argv", argv),
                    patch(
                        "codex_package.cli.read_workspace_version", return_value="1.2.3"
                    ),
                ):
                    args = parse_args()
                self.assertEqual(args.variant, variant or "codex")


def package_inputs(
    root: Path, spec: TargetSpec
) -> tuple[PackageInputs, dict[str, bytes]]:
    root.mkdir()
    expected_payloads = {}

    def payload(name: str, destination: str) -> Path:
        path = root / name
        content = f"stage-only:{spec.target}:{name}\n".encode("utf-8")
        path.write_bytes(content)
        path.chmod(0o755)
        expected_payloads[destination] = content
        return path

    inputs = PackageInputs(
        entrypoint_bin=payload("entrypoint", f"bin/hepta{spec.exe_suffix}"),
        code_mode_host_bin=payload(
            "code-mode-host", f"bin/codex-code-mode-host{spec.exe_suffix}"
        ),
        rg_bin=payload("rg", f"codex-path/rg{spec.exe_suffix}"),
        zsh_bin=(
            payload("zsh", "codex-resources/zsh/bin/zsh")
            if not spec.is_windows
            else None
        ),
        bwrap_bin=payload("bwrap", "codex-resources/bwrap") if spec.is_linux else None,
        codex_command_runner_bin=(
            payload("command-runner", "codex-resources/codex-command-runner.exe")
            if spec.is_windows
            else None
        ),
        codex_windows_sandbox_setup_bin=(
            payload("sandbox-setup", "codex-resources/codex-windows-sandbox-setup.exe")
            if spec.is_windows
            else None
        ),
        codex_fs_helper_bin=(
            payload("fs-helper", "codex-resources/codex-fs-helper.exe")
            if spec.is_windows
            else None
        ),
    )
    return inputs, expected_payloads


if __name__ == "__main__":
    unittest.main()
