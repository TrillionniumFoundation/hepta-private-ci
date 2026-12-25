#!/usr/bin/env python3
"""Exercise the actual canary shell with a spy, without compiling or running V8."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]


def smoke_step():
    workflow = (ROOT / ".github/workflows/v8-canary.yml").read_text()
    step = workflow.split("      - name: Smoke test staged artifact with Cargo\n", 1)[
        1
    ].split("\n      - name:", 1)[0]
    environment, script = step.split("        run: |\n", 1)
    overrides = {}
    for line in environment.splitlines():
        if line.startswith("          RUSTUP_TOOLCHAIN:"):
            overrides["RUSTUP_TOOLCHAIN"] = json.loads(line.split(":", 1)[1])
    return textwrap.dedent(script), overrides


def pin_step():
    workflow = (ROOT / ".github/workflows/v8-canary.yml").read_text()
    step = workflow.split("      - name: Pin installed Cargo binary\n", 1)[1].split(
        "\n      - name:", 1
    )[0]
    return textwrap.dedent(step.split("        run: |\n", 1)[1])


class V8SmokeToolchainTests(unittest.TestCase):
    def invoke(
        self,
        target,
        host,
        sandbox,
        *,
        missing=False,
        exit_code=0,
        workspace_channel="1.99.0",
        seed_target_cache=False,
        cargo_channel=None,
        rustc_channel=None,
    ):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "codex-rs").mkdir()
            (root / "codex-rs/rust-toolchain.toml").write_text(
                f'[toolchain]\nchannel = "{workspace_channel}"\n'
            )
            dependency = root / "registry/v8-150.4.0"
            dependency.mkdir(parents=True)
            (dependency / "rust-toolchain.toml").write_text(
                '[toolchain]\nchannel = "1.91.0"\n'
            )
            stage = root / "dist" / target
            stage.mkdir(parents=True)
            (stage / "librusty_v8_fixture.a.gz").touch()
            if not missing:
                (stage / "src_binding_fixture.rs").touch()
            temporary = root / "job-temp"
            temporary.mkdir()
            legacy_target = temporary / f"rusty-v8-cargo-smoke-{target}-{sandbox}"
            isolated_target = temporary / (
                f"rusty-v8-cargo-smoke-{target}-{sandbox}-rustc-{workspace_channel}"
            )
            other_target = temporary / (
                f"rusty-v8-cargo-smoke-{target}-{sandbox}-rustc-1.91.0"
            )
            if seed_target_cache:
                for target_dir in (legacy_target, isolated_target, other_target):
                    target_dir.mkdir()
                    (target_dir / "previous-compiler-artifact").write_text("stale")
            binary_dir = root / "bin"
            binary_dir.mkdir()
            uname = binary_dir / "uname"
            uname.write_text(f'#!/bin/sh\nprintf "%s\\n" "{host}"\n')
            uname.chmod(0o755)
            # Model rustup's ambient override and workspace-file precedence.
            # The real workflow shell must select the workspace toolchain before
            # pinning its child Cargo process across a registry-crate cwd change.
            rustup = binary_dir / "rustup"
            rustup.write_text(
                f"#!{sys.executable}\n"
                "import os,pathlib,sys,tomllib\n"
                "assert sys.argv[1:] == ['show', 'active-toolchain']\n"
                "channel = os.environ.get('RUSTUP_TOOLCHAIN') or "
                "tomllib.loads(pathlib.Path('rust-toolchain.toml').read_text())"
                "['toolchain']['channel']\n"
                "print(channel + ' (fixture selection)')\n"
            )
            rustup.chmod(0o755)
            output = root / "observation.json"
            cargo = binary_dir / "cargo-spy"
            cargo.write_text(
                f"#!{sys.executable}\n"
                "import json,os,pathlib,sys\n"
                "if sys.argv[1:] == ['--version']:\n"
                "    print('cargo ' + os.environ['SPY_CARGO_CHANNEL'] + ' (fixture)')\n"
                "    sys.exit(0)\n"
                "keys=('RUSTUP_TOOLCHAIN','CARGO_TARGET_DIR','RUSTY_V8_ARCHIVE',"
                "'RUSTY_V8_SRC_BINDING_PATH','RUSTC','RUSTY_V8_EXPECT_SANDBOX')\n"
                "record={'args':sys.argv[1:],'cwd':os.getcwd(),"
                "'env':{k:os.environ.get(k) for k in keys}}\n"
                "target=pathlib.Path(os.environ['CARGO_TARGET_DIR'])\n"
                "record['target_entries']=sorted(p.name for p in target.iterdir()) "
                "if target.is_dir() else None\n"
                "os.chdir(os.environ['SPY_DEPENDENCY'])\n"
                "record['dependency_toolchain']=os.environ.get('RUSTUP_TOOLCHAIN')\n"
                "pathlib.Path(os.environ['SPY_OUTPUT']).write_text(json.dumps(record))\n"
                "sys.exit(int(os.environ['SPY_EXIT']))\n"
            )
            cargo.chmod(0o755)
            rustc = binary_dir / "rustc"
            rustc.write_text(
                f"#!{sys.executable}\n"
                "import os,sys\n"
                "assert sys.argv[1:] == ['--version']\n"
                "print('rustc ' + os.environ['SPY_RUSTC_CHANNEL'] + ' (fixture)')\n"
            )
            rustc.chmod(0o755)
            script, overrides = smoke_step()
            env = dict(
                os.environ,
                PATH=f"{binary_dir}{os.pathsep}{os.environ['PATH']}",
                TARGET=target,
                SANDBOX=sandbox,
                RUNNER_TEMP=str(temporary),
                GITHUB_WORKSPACE=str(root),
                CARGO_WORKSPACE_TOOLCHAIN=str(cargo),
                RUSTC_WORKSPACE_TOOLCHAIN=str(rustc),
                SPY_CARGO_CHANNEL=cargo_channel or workspace_channel,
                SPY_RUSTC_CHANNEL=rustc_channel or workspace_channel,
                RUSTUP_TOOLCHAIN="1.91.0",
                SPY_DEPENDENCY=str(dependency),
                SPY_OUTPUT=str(output),
                SPY_EXIT=str(exit_code),
            )
            env.update(overrides)
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-c", script],
                cwd=root,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            record = json.loads(output.read_text()) if output.exists() else None
            if record is not None:
                record["expected_target_dir"] = str(isolated_target)
                record["expected_isolated_target_dir"] = str(isolated_target)
                record["legacy_cache_preserved"] = (
                    legacy_target / "previous-compiler-artifact"
                ).is_file()
                record["other_compiler_cache_preserved"] = (
                    other_target / "previous-compiler-artifact"
                ).is_file()
                record["expected_cwd"] = str(root / "codex-rs")
                record["expected_archive"] = str(stage / "librusty_v8_fixture.a.gz")
                record["expected_binding"] = str(stage / "src_binding_fixture.rs")
            return result, record

    def test_actual_shell_pins_children_and_preserves_all_native_smoke_selectors(self):
        for target, host in (
            ("x86_64-apple-darwin", "x86_64"),
            ("aarch64-apple-darwin", "arm64"),
            ("x86_64-unknown-linux-gnu", "x86_64"),
            ("aarch64-unknown-linux-gnu", "aarch64"),
        ):
            for sandbox in ("false", "true"):
                with self.subTest(target=target, sandbox=sandbox):
                    result, record = self.invoke(target, host, sandbox)
                    self.assertEqual(result.returncode, 0, result.stdout)
                    self.assertEqual(record["env"]["RUSTUP_TOOLCHAIN"], "1.99.0")
                    self.assertEqual(record["dependency_toolchain"], "1.99.0")
                    expected = ["test", "-p", "codex-v8-poc", "--no-default-features"]
                    if sandbox == "true":
                        expected += ["--features", "sandbox"]
                    self.assertEqual(record["args"], expected)
                    self.assertEqual(record["cwd"], record["expected_cwd"])
                    for name, expected_key in (
                        ("CARGO_TARGET_DIR", "expected_target_dir"),
                        ("RUSTY_V8_ARCHIVE", "expected_archive"),
                        ("RUSTY_V8_SRC_BINDING_PATH", "expected_binding"),
                    ):
                        self.assertEqual(record["env"][name], record[expected_key])

    def test_actual_shell_keeps_missing_staged_binding_fatal(self):
        result, record = self.invoke(
            "x86_64-apple-darwin", "x86_64", "false", missing=True
        )
        self.assertEqual(result.returncode, 1)
        self.assertIsNone(record)
        self.assertIn("Missing staged archive or binding", result.stdout)

    def test_actual_shell_propagates_smoke_failure(self):
        result, record = self.invoke(
            "x86_64-apple-darwin", "x86_64", "true", exit_code=37
        )
        self.assertEqual(result.returncode, 37)
        self.assertEqual(record["env"]["RUSTUP_TOOLCHAIN"], "1.99.0")

    def test_actual_shell_cleans_only_the_selected_compiler_target(self):
        for channel in ("1.99.0", "1.100.0"):
            with self.subTest(channel=channel):
                result, record = self.invoke(
                    "x86_64-unknown-linux-gnu",
                    "x86_64",
                    "true",
                    workspace_channel=channel,
                    seed_target_cache=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual(
                    record["env"]["CARGO_TARGET_DIR"],
                    record["expected_isolated_target_dir"],
                )
                self.assertEqual(record["target_entries"], [])
                self.assertTrue(record["legacy_cache_preserved"])
                self.assertTrue(record["other_compiler_cache_preserved"])
                self.assertEqual(record["env"]["RUSTUP_TOOLCHAIN"], channel)
                self.assertEqual(record["dependency_toolchain"], channel)

    def test_actual_shell_rejects_mismatched_cargo_before_invoking_smoke(self):
        result, record = self.invoke(
            "x86_64-unknown-linux-gnu", "x86_64", "true", cargo_channel="1.91.0"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(record)
        self.assertIn("differ from workspace", result.stdout)

    def test_actual_shell_rejects_mismatched_rustc_before_invoking_smoke(self):
        result, record = self.invoke(
            "x86_64-unknown-linux-gnu", "x86_64", "false", rustc_channel="1.91.0"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(record)
        self.assertIn("differ from workspace", result.stdout)

    def test_actual_shell_rejects_unpinned_workspace_channel(self):
        result, record = self.invoke(
            "x86_64-unknown-linux-gnu", "x86_64", "true", workspace_channel="stable"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(record)
        self.assertIn("explicit stable workspace toolchain version", result.stdout)

    def test_actual_shell_binds_the_matching_compiler_and_exact_sandbox_expectation(
        self,
    ):
        for sandbox in ("false", "true"):
            with self.subTest(sandbox=sandbox):
                result, record = self.invoke(
                    "x86_64-unknown-linux-gnu", "x86_64", sandbox
                )
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertTrue(record["env"]["RUSTC"].endswith("/rustc"))
                self.assertEqual(record["env"]["RUSTY_V8_EXPECT_SANDBOX"], sandbox)

    def invoke_pin(self, *, missing=None):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "codex-rs").mkdir()
            binary_dir = root / "bin"
            binary_dir.mkdir()
            tools = {name: binary_dir / name for name in ("cargo", "rustc")}
            for name, path in tools.items():
                if name != missing:
                    path.write_text("#!/bin/sh\nexit 0\n")
                    path.chmod(0o755)
            rustup = binary_dir / "rustup"
            rustup.write_text(
                f"#!{sys.executable}\n"
                "import os,sys\n"
                "args=sys.argv[1:]\n"
                "if args == ['show','active-toolchain']:\n"
                "    assert 'RUSTUP_TOOLCHAIN' not in os.environ\n"
                "    print('1.99.0-fixture-host (workspace override)')\n"
                "else:\n"
                "    assert args[:3] == ['which','--toolchain','1.99.0-fixture-host']\n"
                "    assert len(args) == 4 and args[3] in ('cargo','rustc')\n"
                "    print(os.environ['PIN_' + args[3].upper()])\n"
            )
            rustup.chmod(0o755)
            output = root / "environment"
            env = dict(
                os.environ,
                PATH=f"{binary_dir}{os.pathsep}{os.environ['PATH']}",
                GITHUB_ENV=str(output),
                RUSTUP_TOOLCHAIN="1.91.0",
                PIN_CARGO=str(tools["cargo"]),
                PIN_RUSTC=str(tools["rustc"]),
            )
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-c", pin_step()],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            observed = output.read_text() if output.exists() else ""
            expected = (
                f"CARGO_WORKSPACE_TOOLCHAIN={tools['cargo']}\n"
                f"RUSTC_WORKSPACE_TOOLCHAIN={tools['rustc']}\n"
            )
            return result, observed, expected

    def test_pin_publishes_both_executables_from_the_exact_workspace_toolchain(self):
        result, observed, expected = self.invoke_pin()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(observed, expected)

    def test_pin_rejects_missing_cargo_without_publishing_environment(self):
        result, observed, _ = self.invoke_pin(missing="cargo")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(observed, "")

    def test_pin_rejects_missing_rustc_without_publishing_environment(self):
        result, observed, _ = self.invoke_pin(missing="rustc")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(observed, "")


if __name__ == "__main__":
    unittest.main()
