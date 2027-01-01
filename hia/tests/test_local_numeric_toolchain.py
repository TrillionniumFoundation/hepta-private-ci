#!/usr/bin/env python3
"""Check separate complete module groups and the original CLI admission path."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import build

EXPECTED_MAIN_MODULE_ORDER_SHA256 = "a091705344fa84980a5929a6a7a1fe1583bfc3f861c363bce22b6a9be6c1913c"
MODULE = "gaussian_pairwise_frame"
LOCAL_FILE = "gaussian_pairwise_toolchain.json"


class ToolchainGroups(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.main = json.loads((REPO / "hia/toolchain.json").read_bytes())
        self.local = json.loads((REPO / "hia" / LOCAL_FILE).read_bytes())
        self.write_locks()

    def write_locks(self):
        (self.root / "toolchain.json").write_text(json.dumps(self.main))
        (self.root / LOCAL_FILE).write_text(json.dumps(self.local))

    def test_complete_main_order_and_platforms_are_retained(self):
        selection = build.select_module_toolchain(self.root)
        order = json.dumps(selection["lock"]["modules"], separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(order).hexdigest(),
                         EXPECTED_MAIN_MODULE_ORDER_SHA256)
        self.assertEqual(len(selection["lock"]["modules"]), 190)
        self.assertEqual(selection["lock"]["platform_components"], ["fd_transfer", "fd_sync"])
        self.assertEqual((selection["scope"], selection["local_numeric_module"]), ("main", None))
        self.assertEqual(selection["lock"], self.main)
        self.assertEqual(set(selection["source_inputs"]),
                         {self.root / "toolchain.json", self.root / LOCAL_FILE})

    def test_explicit_local_selects_its_entire_single_module_lock(self):
        selection = build.select_module_toolchain(self.root, MODULE)
        self.assertEqual(selection["lock"], self.local)
        self.assertEqual(selection["lock"]["modules"], [MODULE])
        self.assertEqual(selection["lock"]["platform_components"], [])
        self.assertEqual((selection["scope"], selection["local_numeric_module"]),
                         ("local_numeric", MODULE))
        self.assertNotIn(MODULE, self.main["modules"])

    def test_unregistered_selection_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not registered"):
            build.select_module_toolchain(self.root, "ndu_fixed")

    def test_missing_registration_cannot_select_local_module(self):
        self.main["local_numeric_toolchains"] = {}
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "not registered"):
            build.select_module_toolchain(self.root, MODULE)

    def test_unregistered_descriptor_is_refused(self):
        self.main["local_numeric_toolchains"]["ndu_fixed"] = LOCAL_FILE
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "unregistered local"):
            build.module_toolchains(self.root)

    def test_wrong_local_path_is_refused(self):
        self.main["local_numeric_toolchains"][MODULE] = "../toolchain.json"
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "unregistered local"):
            build.module_toolchains(self.root)

    def test_main_duplicate_is_refused(self):
        self.main["modules"].append(self.main["modules"][0])
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "unique named modules"):
            build.module_toolchains(self.root)

    def test_cross_group_module_is_refused(self):
        self.main["modules"].append(MODULE)
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "independent local toolchain"):
            build.module_toolchains(self.root)

    def test_combined_allocator_profile_is_refused(self):
        self.main["gaussian_pairwise_allocator_profile"] = "libc-calloc-free-v1"
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "independent local toolchain"):
            build.module_toolchains(self.root)

    def test_duplicate_local_module_is_refused(self):
        self.local["modules"].append(MODULE)
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "inventory or profile differs"):
            build.module_toolchains(self.root)

    def test_production_module_cannot_be_hidden_in_local_lock(self):
        self.local["modules"].append("ndu_fixed")
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "inventory or profile differs"):
            build.module_toolchains(self.root)

    def test_each_common_compiler_binding_is_checked(self):
        for field in ("schema", "repository", "revision", "codex_baseline", "target",
                      "borrowed_buffer_capacity", "bootstrap_sha256"):
            with self.subTest(field=field):
                original = self.local[field]
                self.local[field] = -1 if isinstance(original, int) else "different"
                self.write_locks()
                with self.assertRaisesRegex(ValueError, "compiler or target binding differs"):
                    build.module_toolchains(self.root)
                self.local[field] = original

    def test_local_profiles_cannot_expand(self):
        edits = [
            ("entry_profiles", {MODULE: "u64-pair-to-u64-v1"}),
            ("platform_components", ["fd_transfer"]),
            ("memory_profiles", {"ndu_fixed": "other"}),
            ("gaussian_pairwise_allocator_profile", "unrestricted"),
        ]
        for field, value in edits:
            with self.subTest(field=field):
                original = copy.deepcopy(self.local[field])
                self.local[field] = value
                self.write_locks()
                with self.assertRaisesRegex(ValueError, "inventory or profile differs"):
                    build.module_toolchains(self.root)
                self.local[field] = original

    def test_extra_local_lock_field_is_refused(self):
        self.local["local_numeric_toolchains"] = {MODULE: LOCAL_FILE}
        self.write_locks()
        with self.assertRaisesRegex(ValueError, "fields differ"):
            build.module_toolchains(self.root)

    def test_local_lock_symlink_is_refused(self):
        target = self.root / "other.json"
        (self.root / LOCAL_FILE).rename(target)
        (self.root / LOCAL_FILE).symlink_to(target)
        with self.assertRaisesRegex(ValueError, "regular source file"):
            build.module_toolchains(self.root)


class StopBeforeCompiler(Exception):
    pass


class OriginalCliSelection(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / "not-built"
        self.prefix = ["build.py", "--hepta-root", str(Path(self.temp.name) / "compiler"),
                       "--output", str(self.output)]
        self.native = [
            "--native-source-producer", "selection.json",
            "--native-source-layout", "hia/native_source_layout.selection.json",
            "--native-archive", "hia/native_archive.selection.json",
            "--native-elf-naming", "hia/native_elf_naming.selection.json",
            "--native-elf-shared", "hia/native_elf_shared.selection.json",
        ]

    def reaches_compiler_admission(self, suffix):
        captured = []
        select = build.select_module_toolchain

        def capture(*args, **kwargs):
            value = select(*args, **kwargs)
            captured.append(value)
            return value

        with mock.patch.object(sys, "argv", self.prefix + suffix), \
                mock.patch.object(build, "ROOT", REPO / "hia"), \
                mock.patch.object(build, "select_module_toolchain", side_effect=capture), \
                mock.patch.object(build, "git", side_effect=StopBeforeCompiler) as git:
            with self.assertRaises(StopBeforeCompiler):
                build.main()
            self.assertEqual(git.call_count, 1)
            self.assertEqual(git.call_args.args[1:], ("rev-parse", "HEAD"))
        self.assertFalse(self.output.exists())
        self.assertEqual(len(captured), 1)
        return captured[0]

    def test_original_ndu_cli_reaches_compiler_admission_with_complete_main_lock(self):
        selection = self.reaches_compiler_admission(self.native)
        self.assertEqual((selection["scope"], len(selection["lock"]["modules"])),
                         ("main", 190))
        self.assertNotIn(MODULE, selection["lock"]["modules"])

    def test_explicit_gaussian_cli_reaches_compiler_admission_with_its_local_lock(self):
        selection = self.reaches_compiler_admission(["--local-numeric", MODULE])
        self.assertEqual((selection["scope"], selection["lock"]["modules"]),
                         ("local_numeric", [MODULE]))

    def test_gaussian_with_original_native_only_options_keeps_original_refusal(self):
        error = io.StringIO()
        with mock.patch.object(sys, "argv",
                               self.prefix + self.native + ["--local-numeric", MODULE]), \
                mock.patch.object(build, "ROOT", REPO / "hia"), \
                mock.patch.object(build, "git") as git, contextlib.redirect_stderr(error):
            with self.assertRaises(SystemExit) as result:
                build.main()
        self.assertEqual(result.exception.code, 2)
        self.assertIn("requires native-selfhost and explicit GNU postprocessing", error.getvalue())
        git.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_local_seed_build_keeps_original_refusal(self):
        error = io.StringIO()
        with mock.patch.object(sys, "argv",
                               self.prefix + ["--local-numeric", MODULE, "--seed-only"]), \
                mock.patch.object(build, "ROOT", REPO / "hia"), \
                mock.patch.object(build, "git") as git, contextlib.redirect_stderr(error):
            with self.assertRaises(SystemExit) as result:
                build.main()
        self.assertEqual(result.exception.code, 2)
        self.assertIn("requires the actual complete B3 build", error.getvalue())
        git.assert_not_called()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
