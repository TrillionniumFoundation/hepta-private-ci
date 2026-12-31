"""Admission regressions for the Ubuntu 26.04 packaged conffile layout."""

import ast
import hashlib
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from linux_runtime_apparmor import verify_ubuntu26_apparmor_conffile


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux profile admission")
class AppArmorConffileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = Path(temporary.name) / "bwrap-userns-restrict"
        self.content = b"packaged profile fixture\n"
        self.profile.write_bytes(self.content)
        self.checksum = hashlib.md5(self.content, usedforsecurity=False).hexdigest()
        self.release = 'ID=ubuntu\nVERSION_ID="26.04"\n'
        self.owner = f"apparmor: {self.profile}\n"
        self.header = "apparmor\t5.0.2-0ubuntu1~26.04.1\tinstall ok installed"
        self.entry = f" {self.profile} {self.checksum}"
        self.owner_code = 0
        self.package_code = 0
        self.metadata = SimpleNamespace(
            st_mode=stat.S_IFREG | 0o644, st_uid=0, st_gid=0, st_nlink=1
        )
        self.receipt = {}

    def probe(self, argv, **kwargs):
        self.assertEqual(
            kwargs,
            {"capture_output": True, "text": True, "timeout": 10, "check": False},
        )
        if argv[1] == "-S":
            return subprocess.CompletedProcess(argv, self.owner_code, self.owner, "")
        self.assertEqual(argv[1], "-W")
        return subprocess.CompletedProcess(
            argv, self.package_code, self.header + "\n" + self.entry + "\n", ""
        )

    def verify(self):
        with (
            patch("linux_runtime_apparmor.Path.read_text", return_value=self.release),
            patch("linux_runtime_apparmor.subprocess.run", side_effect=self.probe),
            patch("linux_runtime_apparmor.os.fstat", return_value=self.metadata),
        ):
            verify_ubuntu26_apparmor_conffile(self.profile, self.receipt)

    def test_installed_pristine_base_package_conffile_is_identified(self):
        self.verify()
        self.assertEqual(
            self.receipt["apparmor_profile_provenance"],
            {
                "layout": "ubuntu26_apparmor_conffile",
                "package": "apparmor",
                "version": "5.0.2-0ubuntu1~26.04.1",
                "path": str(self.profile),
                "conffile_md5": self.checksum,
                "sha256": hashlib.sha256(self.content).hexdigest(),
                "bytes": len(self.content),
            },
        )

    def test_ubuntu24_cannot_use_the_direct_conffile_fallback(self):
        self.release = 'ID=ubuntu\nVERSION_ID="24.04"\n'
        with self.assertRaisesRegex(RuntimeError, "required on this release"):
            self.verify()
        self.assertNotIn("apparmor_profile_owner", self.receipt)

    def test_other_distributions_cannot_use_the_fallback(self):
        self.release = 'ID=debian\nVERSION_ID="26.04"\n'
        with self.assertRaisesRegex(RuntimeError, "required on this release"):
            self.verify()

    def test_unreviewed_ubuntu_releases_cannot_use_the_fallback(self):
        self.release = 'ID=ubuntu\nVERSION_ID="28.04"\n'
        with self.assertRaisesRegex(RuntimeError, "required on this release"):
            self.verify()

    def test_duplicate_release_identity_is_rejected(self):
        self.release += "VERSION_ID=26.04\n"
        with self.assertRaisesRegex(RuntimeError, "ambiguous"):
            self.verify()

    def test_missing_release_identity_is_rejected(self):
        self.release = "ID=ubuntu\n"
        with self.assertRaisesRegex(RuntimeError, "required on this release"):
            self.verify()

    def test_owner_probe_failure_is_retained(self):
        self.owner_code = 1
        with self.assertRaisesRegex(RuntimeError, "profile_owner probe failed: 1"):
            self.verify()
        self.assertEqual(self.receipt["apparmor_profile_owner"]["returncode"], 1)

    def test_foreign_package_owner_is_rejected(self):
        self.owner = f"apparmor-profiles: {self.profile}\n"
        with self.assertRaisesRegex(RuntimeError, "owned exclusively"):
            self.verify()

    def test_multiple_owner_records_are_rejected(self):
        self.owner += self.owner
        with self.assertRaisesRegex(RuntimeError, "owned exclusively"):
            self.verify()

    def test_package_probe_failure_is_retained(self):
        self.package_code = 1
        with self.assertRaisesRegex(RuntimeError, "apparmor_package probe failed: 1"):
            self.verify()
        self.assertEqual(self.receipt["apparmor_package"]["returncode"], 1)

    def test_noninstalled_package_is_rejected(self):
        self.header = self.header.replace("install ok installed", "deinstall ok config-files")
        with self.assertRaisesRegex(RuntimeError, "identified installed package"):
            self.verify()

    def test_inconsistent_package_identity_is_rejected(self):
        self.header = self.header.replace("apparmor\t", "apparmor-profiles\t")
        with self.assertRaisesRegex(RuntimeError, "identified installed package"):
            self.verify()

    def test_missing_package_version_is_rejected(self):
        self.header = "apparmor\t\tinstall ok installed"
        with self.assertRaisesRegex(RuntimeError, "identified installed package"):
            self.verify()

    def test_undeclared_conffile_is_rejected(self):
        self.entry = ""
        with self.assertRaisesRegex(RuntimeError, "unique active"):
            self.verify()

    def test_different_declared_path_is_rejected(self):
        self.entry = f" /etc/apparmor.d/other {self.checksum}"
        with self.assertRaisesRegex(RuntimeError, "unique active"):
            self.verify()

    def test_obsolete_conffile_is_rejected(self):
        self.entry += " obsolete"
        with self.assertRaisesRegex(RuntimeError, "unique active"):
            self.verify()

    def test_duplicate_conffile_is_rejected(self):
        self.entry += "\n" + self.entry
        with self.assertRaisesRegex(RuntimeError, "unique active"):
            self.verify()

    def test_malformed_conffile_checksum_is_rejected(self):
        self.entry = f" {self.profile} not-a-checksum"
        with self.assertRaisesRegex(RuntimeError, "unique active"):
            self.verify()

    def test_modified_conffile_is_rejected(self):
        self.profile.write_bytes(self.content + b"local modification\n")
        with self.assertRaisesRegex(RuntimeError, "differs from the package"):
            self.verify()
        self.assertNotIn("apparmor_profile_provenance", self.receipt)

    def test_missing_conffile_is_rejected(self):
        self.profile.unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

    def test_symlink_conffile_is_rejected(self):
        target = self.profile.with_suffix(".original")
        self.profile.rename(target)
        self.profile.symlink_to(target)
        with self.assertRaises(OSError):
            self.verify()

    def test_group_writable_conffile_is_rejected(self):
        self.metadata.st_mode |= 0o020
        with self.assertRaisesRegex(RuntimeError, "protected package-file"):
            self.verify()

    def test_world_writable_conffile_is_rejected(self):
        self.metadata.st_mode |= 0o002
        with self.assertRaisesRegex(RuntimeError, "protected package-file"):
            self.verify()

    def test_nonroot_conffile_is_rejected(self):
        self.metadata.st_uid = 1000
        with self.assertRaisesRegex(RuntimeError, "protected package-file"):
            self.verify()

    def test_nonroot_group_conffile_is_rejected(self):
        self.metadata.st_gid = 1000
        with self.assertRaisesRegex(RuntimeError, "protected package-file"):
            self.verify()

    def test_hardlinked_conffile_is_rejected(self):
        self.metadata.st_nlink = 2
        with self.assertRaisesRegex(RuntimeError, "protected package-file"):
            self.verify()

    def test_nonregular_conffile_is_rejected(self):
        self.metadata.st_mode = stat.S_IFIFO | 0o644
        with self.assertRaisesRegex(RuntimeError, "protected package-file"):
            self.verify()

    def run_profile_guard(self, packaged):
        source = Path(__file__).resolve().parents[1] / "check_linux_runtime_prerequisites.py"
        module = ast.parse(source.read_text())
        guards = [
            node
            for node in ast.walk(module)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Attribute)
            and node.test.attr == "require_apparmor_profile"
        ]
        self.assertEqual(len(guards), 1)
        block = compile(ast.Module(body=guards, type_ignores=[]), str(source), "exec")
        with (
            patch("linux_runtime_apparmor.Path.read_text", return_value=self.release),
            patch("subprocess.run", side_effect=self.probe) as probes,
            patch("linux_runtime_apparmor.os.fstat", return_value=self.metadata),
            patch(
                "linux_runtime_apparmor.verify_ubuntu26_apparmor_conffile",
                wraps=verify_ubuntu26_apparmor_conffile,
            ) as fallback,
        ):
            exec(
                block,
                {
                    "options": SimpleNamespace(require_apparmor_profile=True),
                    "packaged": packaged,
                    "installed": self.profile,
                    "receipt": self.receipt,
                    "subprocess": subprocess,
                    "verify_ubuntu26_apparmor_conffile": fallback,
                },
            )
        return probes, fallback

    def test_legacy_pair_keeps_original_package_and_owner_probes(self):
        packaged = self.profile.with_suffix(".packaged")
        packaged.write_bytes(self.content)
        self.release = 'ID=ubuntu\nVERSION_ID="24.04"\n'
        probes, fallback = self.run_profile_guard(packaged)
        self.assertEqual(len(probes.call_args_list), 2)
        self.assertEqual(probes.call_args_list[0].args[0][-1], "apparmor-profiles")
        self.assertEqual(probes.call_args_list[1].args[0], ["dpkg-query", "-S", str(packaged)])
        fallback.assert_not_called()

    def test_mismatched_legacy_pair_cannot_fall_back_on_ubuntu26(self):
        packaged = self.profile.with_suffix(".packaged")
        packaged.write_bytes(b"different packaged content\n")
        with self.assertRaisesRegex(RuntimeError, "differs from the package"):
            self.run_profile_guard(packaged)
        self.assertNotIn("apparmor_distribution", self.receipt)
        self.assertNotIn("apparmor_profile_provenance", self.receipt)

    def test_missing_installed_profile_cannot_fall_back(self):
        self.profile.unlink()
        with self.assertRaisesRegex(RuntimeError, "requires its packaged"):
            self.run_profile_guard(self.profile.with_suffix(".absent"))
        self.assertNotIn("apparmor_distribution", self.receipt)

    def test_legacy_required_gate_rejects_missing_package_on_ubuntu24(self):
        self.release = 'ID=ubuntu\nVERSION_ID="24.04"\n'
        with self.assertRaisesRegex(RuntimeError, "required on this release"):
            self.run_profile_guard(self.profile.with_suffix(".absent"))

    def test_ubuntu26_required_gate_demands_actual_conffile_provenance(self):
        probes, fallback = self.run_profile_guard(self.profile.with_suffix(".absent"))
        self.assertEqual(len(probes.call_args_list), 2)
        fallback.assert_called_once_with(self.profile, self.receipt)
        self.assertEqual(
            self.receipt["apparmor_profile_provenance"]["sha256"],
            hashlib.sha256(self.content).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
