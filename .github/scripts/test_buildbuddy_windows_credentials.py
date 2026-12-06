#!/usr/bin/env python3
"""Synthetic native Windows ACL, helper and child-lifetime qualification."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import buildbuddy_windows_credentials as windows
from buildbuddy_windows_security import WindowsSecurity
import run_bazel_with_buildbuddy as wrapper


class WindowsActivationGateTests(unittest.TestCase):
    def test_windows_default_is_secure_without_opt_in_or_with_legacy_flag(self):
        for flag in (None, "false", "true"):
            environment = {
                "BUILDBUDDY_API_KEY": "synthetic-api-key",
                "RUNNER_OS": "Windows",
            }
            if flag is not None:
                environment["HEPTA_BUILDBUDDY_WINDOWS_HELPER"] = flag
            with (
                self.subTest(flag=flag),
                patch.object(wrapper, "os", SimpleNamespace(name="nt")),
            ):
                command = wrapper.bazel_command("build", "//fixture", env=environment)
                self.assertFalse(any("synthetic-api-key" in arg for arg in command))
                self.assertTrue(
                    any(
                        arg.endswith("buildbuddy_windows_credentials.cmd")
                        for arg in command
                    )
                )
                self.assertEqual(command.count("--batch"), 1)
                self.assertTrue(wrapper.uses_windows_credential_helper(environment))

    def test_native_transport_selection_requires_the_windows_host(self):
        for platform, flag, expected in (
            ("posix", "true", False),
            ("posix", "false", False),
            ("nt", "false", True),
            ("nt", "true", True),
        ):
            with (
                self.subTest(platform=platform, flag=flag),
                patch.object(wrapper, "os", SimpleNamespace(name=platform)),
            ):
                self.assertEqual(
                    wrapper.uses_windows_credential_helper(
                        {"HEPTA_BUILDBUDDY_WINDOWS_HELPER": flag}
                    ),
                    expected,
                )


@unittest.skipUnless(os.name == "nt", "requires actual Windows ACL and process APIs")
class NativeWindowsCredentialTests(unittest.TestCase):
    def setUp(self):
        public = {
            "PATH",
            "SYSTEMROOT",
            "SYSTEMDRIVE",
            "TEMP",
            "TMP",
            "COMSPEC",
            "PATHEXT",
            "USERPROFILE",
            "LOCALAPPDATA",
            "APPDATA",
            "OS",
            "PROCESSOR_ARCHITECTURE",
        }
        self.environment = {
            name: os.environ[name] for name in public if name in os.environ
        }
        self.environment.update(
            BUILDBUDDY_API_KEY="synthetic-windows-api-key",
            PYTHONDONTWRITEBYTECODE="1",
        )

    def assert_retired(self, pid):
        import _winapi

        try:
            process = _winapi.OpenProcess(0x100000, False, pid)
        except OSError as error:
            self.assertIn(error.winerror, (87, 1168))
            return
        try:
            self.assertEqual(_winapi.WaitForSingleObject(process, 5000), 0)
        finally:
            _winapi.CloseHandle(process)

    def test_real_owner_and_protected_acl_readback_host_binding_and_cleanup(self):
        for host in sorted(windows.api.HOSTS):
            with (
                self.subTest(host=host),
                windows.credential_environment(
                    ["build"], self.environment, host
                ) as environment,
            ):
                path = Path(environment["HEPTA_RBE_CREDENTIAL_FILE"])
                self.assertEqual(
                    json.loads(WindowsSecurity().read_file(path)),
                    {
                        "schema": windows.api.SCHEMA,
                        "host": host,
                        "BUILDBUDDY_API_KEY": "synthetic-windows-api-key",
                    },
                )
                self.assertTrue(
                    set(windows.api.SECRET_KEYS).isdisjoint(
                        name.upper() for name in environment
                    )
                )
                self.assertEqual(
                    windows.response({"uri": f"https://{host}/service"}, environment),
                    {
                        "headers": {
                            "x-buildbuddy-api-key": ["synthetic-windows-api-key"]
                        }
                    },
                )
                other = (windows.api.HOSTS - {host}).pop()
                with self.assertRaises(ValueError):
                    windows.response({"uri": f"https://{other}/service"}, environment)
            self.assertFalse(path.parent.exists())

    def test_real_extra_acl_grants_are_refused_on_both_file_and_directory(self):
        for parent in (False, True):
            with (
                self.subTest(parent=parent),
                windows.credential_environment(
                    ["build"], self.environment, "remote.buildbuddy.io"
                ) as environment,
            ):
                path = Path(environment["HEPTA_RBE_CREDENTIAL_FILE"])
                target = path.parent if parent else path
                subprocess.run(
                    ["icacls.exe", str(target), "/grant", "*S-1-1-0:(R)"],
                    capture_output=True,
                    check=True,
                )
                with self.assertRaises(ValueError):
                    windows.response(
                        {"uri": "https://remote.buildbuddy.io/service"}, environment
                    )

    def test_system_owned_directory_cannot_supply_credential_material(self):
        with (
            self.assertRaises(ValueError),
            WindowsSecurity().handle(os.environ["SYSTEMROOT"], directory=True),
        ):
            self.fail("system-owned directory accepted as a user credential directory")

    def test_native_hard_link_and_junction_reads_are_refused(self):
        with (
            tempfile.TemporaryDirectory(prefix="hepta-win-links-") as directory,
            windows.credential_environment(
                ["build"], self.environment, "remote.buildbuddy.io"
            ) as environment,
        ):
            path = Path(environment["HEPTA_RBE_CREDENTIAL_FILE"])
            alias = Path(directory) / "alias.json"
            os.link(path, alias)
            try:
                with self.assertRaises(ValueError):
                    WindowsSecurity().read_file(path)
            finally:
                alias.unlink()
            junction = Path(directory) / "junction"
            subprocess.run(
                [
                    "cmd.exe",
                    "/d",
                    "/c",
                    "mklink",
                    "/J",
                    str(junction),
                    str(path.parent),
                ],
                capture_output=True,
                check=True,
            )
            try:
                with self.assertRaises(ValueError):
                    WindowsSecurity().read_file(junction / path.name)
            finally:
                junction.rmdir()

    def test_native_cmd_launcher_handles_spaces_unicode_and_constant_errors(self):
        with (
            tempfile.TemporaryDirectory(prefix="hepta-win-launcher-") as directory,
            windows.credential_environment(
                ["build"], self.environment, "remote.buildbuddy.io"
            ) as environment,
        ):
            root = Path(directory) / "checkout space & percent% bang! unicode-测试"
            root.mkdir()
            scripts = Path(windows.__file__).parent
            for name in (
                "buildbuddy_windows_credentials.cmd",
                "buildbuddy_windows_credentials.py",
                "buildbuddy_windows_security.py",
                "buildbuddy_api_credentials.py",
                "buildbuddy_private_registry.py",
                "buildbuddy_registry_credential_helper.py",
            ):
                shutil.copy2(scripts / name, root / name)
            command = [str(root / "buildbuddy_windows_credentials.cmd"), "get"]
            result = subprocess.run(
                command,
                input=b'{"uri":"https://remote.buildbuddy.io/service"}',
                env=environment,
                capture_output=True,
                check=False,
            )
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            self.assertEqual(
                json.loads(result.stdout),
                {"headers": {"x-buildbuddy-api-key": ["synthetic-windows-api-key"]}},
            )
            result = subprocess.run(
                command,
                input=b'{"uri":"http://remote.buildbuddy.io/service"}',
                env=environment,
                capture_output=True,
                check=False,
            )
            self.assertEqual(
                (result.returncode, result.stdout, result.stderr),
                (1, b"", b"BuildBuddy credential request refused.\r\n"),
            )

    def test_windows_environment_aliases_and_batch_overrides_are_rejected(self):
        for variable in ("OTHER_VARIABLE", "other_variable"):
            with (
                self.subTest(variable=variable),
                self.assertRaises(ValueError),
                windows.credential_environment(
                    ["build"],
                    {**self.environment, variable: "synthetic-windows-api-key"},
                    "remote.buildbuddy.io",
                ),
            ):
                self.fail("aliased key reached child")
        for option in ("--nobatch", "--batch=false"):
            with self.subTest(option=option), self.assertRaises(ValueError):
                wrapper.bazel_command(option, "build", env=self.environment)
        command = wrapper.bazel_command("build", "//fixture", env=self.environment)
        self.assertEqual(command[1], "--batch")
        self.assertTrue(
            any(
                argument.endswith("buildbuddy_windows_credentials.cmd")
                for argument in command
            )
        )
        self.assertFalse(
            any("synthetic-windows-api-key" in argument for argument in command)
        )

    def test_default_preserves_existing_abi_configs_targets_and_payloads(self):
        environment = {**self.environment, "RUNNER_OS": "Windows"}
        for arguments in (
            [
                "--output_user_root=C:\\cache space",
                "test",
                "--config=ci-windows-cross",
                "--",
                "//codex-rs/...",
                "-//codex-rs/cli:excluded",
            ],
            ["build", "--platforms=//:windows_x86_64_msvc", "//codex-rs/cli:codex"],
            ["run", "//codex-rs/cli:codex", "--", "a&b", 'quoted"payload', "测试"],
        ):
            with self.subTest(arguments=arguments):
                # Retain the pre-helper transport as a test-only comparison of
                # ABI, targets and payloads; no environment flag enables it.
                with patch.object(
                    wrapper, "uses_windows_credential_helper", return_value=False
                ):
                    expected = wrapper.bazel_command(*arguments, env=environment)
                actual = wrapper.bazel_command(*arguments, env=environment)
                normalized = [
                    "--remote_header=x-buildbuddy-api-key=synthetic-windows-api-key"
                    if argument.startswith("--credential_helper=")
                    else argument
                    for argument in actual
                    if argument != "--batch"
                ]
                self.assertEqual(normalized, expected)
                self.assertEqual(actual.count("--batch"), 1)
                keyless = {
                    name: value
                    for name, value in environment.items()
                    if name != "BUILDBUDDY_API_KEY"
                }
                self.assertEqual(
                    wrapper.bazel_command(*arguments, env=keyless),
                    wrapper.bazel_command(
                        *arguments,
                        env={**keyless, "HEPTA_BUILDBUDDY_WINDOWS_HELPER": "false"},
                    ),
                )

    def test_native_child_exit_argv_and_environment_are_preserved(self):
        with (
            tempfile.TemporaryDirectory(prefix="hepta-win-child-") as directory,
            windows.credential_environment(
                ["build"], self.environment, "remote.buildbuddy.io"
            ) as environment,
        ):
            result = Path(directory) / "result.json"
            payload = [
                "space target",
                'quote"target',
                "trailing\\",
                "a&b",
                "bang!",
                "测试",
            ]
            source = "import json,os,sys; from pathlib import Path; Path(sys.argv[1]).write_text(json.dumps({'argv':sys.argv[2:],'names':list(os.environ)})); sys.exit(37)"
            status = WindowsSecurity().run_bazel(
                [sys.executable, "-c", source, str(result), *payload], environment
            )
            observation = json.loads(result.read_text())
            self.assertEqual(status, 37)
            self.assertEqual(observation["argv"], payload)
            self.assertTrue(
                set(windows.api.SECRET_KEYS).isdisjoint(
                    name.upper() for name in observation["names"]
                )
            )

    def test_descendants_retire_before_the_credential_context_is_removed(self):
        with (
            tempfile.TemporaryDirectory(prefix="hepta-win-descendant-") as directory,
            windows.credential_environment(
                ["build"], self.environment, "remote.buildbuddy.io"
            ) as environment,
        ):
            result = Path(directory) / "pid.json"
            source = "import subprocess,sys; from pathlib import Path; child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)']); Path(sys.argv[1]).write_text(str(child.pid))"
            self.assertEqual(
                WindowsSecurity().run_bazel(
                    [sys.executable, "-c", source, str(result)], environment
                ),
                0,
            )
            self.assert_retired(int(result.read_text()))
            self.assertTrue(Path(environment["HEPTA_RBE_CREDENTIAL_FILE"]).exists())

    def test_abrupt_wrapper_death_removes_secret_and_retires_owned_job(self):
        with tempfile.TemporaryDirectory(prefix="hepta-win-owner-death-") as directory:
            root = Path(directory)
            ready = root / "ready.json"
            source = root / "owner.py"
            source.write_text(
                "import json,sys\nfrom pathlib import Path\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "from buildbuddy_windows_security import WindowsSecurity\n"
                "security=WindowsSecurity()\n"
                "with security.credential_file(b'synthetic-owned-file') as path:\n"
                "    child=\"import json,os,sys,time; from pathlib import Path; target=Path(sys.argv[1]); temporary=target.with_suffix('.tmp'); temporary.write_text(json.dumps({'pid':os.getpid(),'credential':sys.argv[2]})); temporary.replace(target); time.sleep(120)\"\n"
                "    security.run_bazel([sys.executable,'-c',child,sys.argv[2],str(path)],dict(__import__('os').environ))\n"
            )
            environment = {
                name: value
                for name, value in self.environment.items()
                if name not in windows.api.SECRET_KEYS
            }
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    str(source),
                    str(Path(windows.__file__).parent),
                    str(ready),
                ],
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 15
                while (
                    not ready.exists()
                    and process.poll() is None
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.05)
                self.assertTrue(ready.exists(), "native child did not start")
                record = json.loads(ready.read_text())
                path = Path(record["credential"])
                self.assertTrue(path.exists())
                process.kill()
                process.communicate(timeout=15)
                self.assert_retired(record["pid"])
                self.assertFalse(path.exists())
                path.parent.rmdir()
            finally:
                if process.poll() is None:
                    process.kill()
                process.communicate(timeout=15)


if __name__ == "__main__":
    unittest.main()
