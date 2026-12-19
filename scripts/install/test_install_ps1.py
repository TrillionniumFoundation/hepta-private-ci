#!/usr/bin/env python3
"""Check installer content functions using PowerShell AST and temporary files."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest


INSTALL_SCRIPT = Path(__file__).with_name("install.ps1")
PACKAGE_FILES = (
    "codex-package.json",
    "bin/codex.exe",
    "bin/codex-code-mode-host.exe",
    "codex-path/rg.exe",
    "codex-resources/codex-command-runner.exe",
    "codex-resources/codex-windows-sandbox-setup.exe",
    "codex-resources/codex-fs-helper.exe",
)
LEGACY_FILES = (
    "codex.exe",
    "codex-resources/codex-command-runner.exe",
    "codex-resources/codex-windows-sandbox-setup.exe",
    "codex-resources/rg.exe",
)
DRIVER_SCRIPT = textwrap.dedent(
    r"""
    param(
        [Parameter(Mandatory = $true)][string]$InstallerPath,
        [Parameter(Mandatory = $true)][string]$PackageDirectory,
        [Parameter(Mandatory = $true)][string]$LegacyDirectory
    )

    Set-StrictMode -Version Latest
    $ErrorActionPreference = "Stop"
    $tokens = $null
    $parseErrors = $null
    $installerAst = [System.Management.Automation.Language.Parser]::ParseFile(
        $InstallerPath, [ref]$tokens, [ref]$parseErrors
    )
    if ($null -ne $parseErrors -and $parseErrors.Count -ne 0) {
        throw "Cannot parse installer: $($parseErrors | Out-String)"
    }

    # Only the two actual function bodies become callable. The installer's
    # top-level script block is never invoked or dot-sourced.
    foreach ($functionName in @(
        "Test-PackageContentsAreComplete",
        "Test-LegacyPlatformNpmContentsAreComplete"
    )) {
        $definitions = @($installerAst.EndBlock.Statements | Where-Object {
            $_ -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
            $_.Name -ceq $functionName
        })
        if ($definitions.Count -ne 1) {
            throw "Expected exactly one top-level installer function: $functionName"
        }
        Set-Item -LiteralPath ("Function:\" + $functionName) -Value (
            $definitions[0].Body.GetScriptBlock()
        )
    }

    [ordered]@{
        installerSha256 = (Get-FileHash -LiteralPath $InstallerPath -Algorithm SHA256).Hash.ToLowerInvariant()
        package = (Test-PackageContentsAreComplete -PackageDir $PackageDirectory)
        legacy = (Test-LegacyPlatformNpmContentsAreComplete -PackageDir $LegacyDirectory)
    } | ConvertTo-Json -Compress
    """
).lstrip("\n")


class InstallPs1ContentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.powershell = shutil.which("pwsh") or shutil.which("powershell")
        if cls.powershell is None:
            raise RuntimeError(
                "PowerShell (pwsh or powershell) is required for the "
                "installer completeness behavior tests."
            )

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="codex-install-ps1-v2-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.package = self.root / "package"
        self.legacy = self.root / "legacy"
        for directory, names in (
            (self.package, PACKAGE_FILES),
            (self.legacy, LEGACY_FILES),
        ):
            for name in names:
                path = directory / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"completeness fixture; never executed\n")
        self.driver = self.root / "check-contents.ps1"
        self.driver.write_text(DRIVER_SCRIPT, encoding="utf-8")

        state = self.root / "powershell-state"
        (state / "cache").mkdir(parents=True)
        (state / "config").mkdir()
        self.child_env = os.environ.copy()
        self.child_env.update(
            {
                "POWERSHELL_TELEMETRY_OPTOUT": "1",
                "POWERSHELL_UPDATECHECK": "Off",
                "PSModuleAnalysisCachePath": str(state / "ModuleAnalysisCache"),
                "XDG_CACHE_HOME": str(state / "cache"),
                "XDG_CONFIG_HOME": str(state / "config"),
            }
        )

    def observe_contents(self) -> dict[str, bool]:
        source_hash = hashlib.sha256(INSTALL_SCRIPT.read_bytes()).hexdigest()
        result = subprocess.run(
            [
                self.powershell,
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(self.driver),
                "-InstallerPath",
                str(INSTALL_SCRIPT.resolve()),
                "-PackageDirectory",
                str(self.package),
                "-LegacyDirectory",
                str(self.legacy),
            ],
            cwd=self.root,
            env=self.child_env,
            capture_output=True,
            check=False,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        observation = json.loads(result.stdout)
        self.assertEqual(set(observation), {"installerSha256", "package", "legacy"})
        self.assertEqual(observation.pop("installerSha256"), source_hash)
        for value in observation.values():
            self.assertIs(type(value), bool)
        return observation

    def test_current_package_requires_file_helper_and_accepts_restoration(self) -> None:
        self.assertEqual(self.observe_contents(), {"package": True, "legacy": True})
        helper = self.package / "codex-resources" / "codex-fs-helper.exe"
        helper.unlink()
        self.assertEqual(self.observe_contents(), {"package": False, "legacy": True})
        helper.mkdir()
        self.assertEqual(self.observe_contents(), {"package": False, "legacy": True})
        helper.rmdir()
        helper.write_bytes(b"restored helper fixture; never executed\n")
        self.assertEqual(self.observe_contents(), {"package": True, "legacy": True})

    def test_legacy_four_file_layout_remains_complete_without_helper(self) -> None:
        self.assertFalse((self.legacy / "codex-resources/codex-fs-helper.exe").exists())
        self.assertEqual(self.observe_contents(), {"package": True, "legacy": True})
        ripgrep = self.legacy / "codex-resources" / "rg.exe"
        ripgrep.unlink()
        self.assertEqual(self.observe_contents(), {"package": True, "legacy": False})
        ripgrep.write_bytes(b"restored legacy ripgrep fixture; never executed\n")
        self.assertEqual(self.observe_contents(), {"package": True, "legacy": True})


if __name__ == "__main__":
    unittest.main()
