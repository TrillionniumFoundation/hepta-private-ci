"""Source/profile boundary regressions; these fixtures do not build native code."""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import build_profiles as profiles
import owned_allocator_backend as owned


class BuildProfileTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-profile-test-")
        self.addCleanup(self.temporary.cleanup)
        self.area = Path(self.temporary.name)
        self.repo = self.area / "source"
        (self.repo / "hia").mkdir(parents=True)
        self.raw_lock = (ROOT / "hia/toolchain.json").read_bytes()
        self.lock = profiles.decode(self.raw_lock)
        for name in [*self.lock["modules"], *self.lock["platform_components"]]:
            (self.repo / "hia" / (name + ".hepta")).write_bytes(
                ("unit fixture only: " + name + "\n").encode()
            )
        for name in (
            "build_profiles.py",
            "build.py",
            "toolchain.json",
            "gaussian_pairwise_frame.hepta",
            "gaussian_pairwise_forecast.hepta",
        ):
            shutil.copyfile(ROOT / "hia" / name, self.repo / "hia" / name)
        executable = self.repo / "hia/fixture-observer.py"
        executable.write_bytes(b"#!/usr/bin/env python3\n# unit fixture only\n")
        executable.chmod(0o755)
        self.run_git("init", "-q")
        self.run_git("config", "user.name", "Profile fixture")
        self.run_git("config", "user.email", "profile-fixture@example.invalid")
        self.commit()

    def run_git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.repo), *args], stderr=subprocess.PIPE
        )

    def commit(self):
        self.run_git("add", "hia")
        self.run_git("commit", "-qm", "Exact profile fixture")

    def prepare(self, profile=profiles.NATIVE_PROFILE, name="profile"):
        out = self.area / name
        record = profiles.prepare(self.repo, out, profile)
        digest = profiles.sha(profiles.canonical(record))
        return out, record, digest

    def test_derived_lock_has_only_the_exact_registered_five_deletions(self):
        selected = profiles.decode(
            profiles.selected_lock(self.raw_lock, profiles.NATIVE_PROFILE)
        )
        expected = copy.deepcopy(self.lock)
        for name in reversed(profiles.OWNED_MODULES):
            self.assertEqual(expected["modules"].pop(), name)
            self.assertEqual(
                expected["entry_profiles"].pop(name), "borrowed-buffers-u32-v1"
            )
        self.assertEqual(
            expected.pop("gaussian_pairwise_allocator_profile"), profiles.OWNED_PROFILE
        )
        self.assertEqual(selected, expected)
        self.assertEqual(selected["modules"], self.lock["modules"][:-2])
        self.assertEqual(len(selected["modules"]), 191)
        self.assertEqual(selected["platform_components"], ["fd_transfer", "fd_sync"])
        self.assertEqual(
            profiles.selected_lock(self.raw_lock, profiles.GNU_PROFILE), self.raw_lock
        )
        self.assertEqual(len(self.lock["modules"]), 193)

    def test_original_owned_profile_reader_stays_exact_and_separate(self):
        selected = profiles.decode(
            profiles.selected_lock(self.raw_lock, profiles.NATIVE_PROFILE)
        )
        self.assertEqual(
            owned.admitted_profile(self.lock, seed_only=False), owned.PROFILE
        )
        self.assertIsNone(owned.admitted_profile(selected, seed_only=False))
        with self.assertRaises(ValueError):
            owned.admitted_profile(self.lock, seed_only=True)
        selected["gaussian_pairwise_allocator_profile"] = owned.PROFILE
        with self.assertRaises(ValueError):
            owned.admitted_profile(selected, seed_only=False)

    def test_all_original_bytes_modes_and_source_head_are_preserved(self):
        before = profiles.source_state(self.repo)
        out, record, digest = self.prepare()
        self.assertEqual(profiles.source_state(self.repo), before)
        self.assertEqual(record["source"], before)
        for name, row in before["files"].items():
            if name != "hia/toolchain.json":
                self.assertEqual(
                    (self.repo / name).read_bytes(), (out / name).read_bytes(), name
                )
            self.assertEqual(
                bool((out / name).stat().st_mode & 0o111), row["mode"] == "100755", name
            )
        self.assertEqual(
            profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, digest), record
        )
        self.assertFalse(record["complete_source_toolchain_selected"])
        self.assertFalse(record["historical_qualification_transferred"])
        self.assertFalse(record["native_qualification_transferred"])
        self.assertFalse(record["whole_native_delivery_qualified"])
        self.assertEqual(record["excluded_modules"], list(profiles.OWNED_MODULES))

    def test_complete_gnu_profile_retains_every_original_input(self):
        out, record, digest = self.prepare(profiles.GNU_PROFILE)
        self.assertTrue(record["complete_source_toolchain_selected"])
        self.assertEqual(record["excluded_modules"], [])
        self.assertEqual(record["expected_build_mode"], "native-selfhost")
        for name in record["source"]["files"]:
            self.assertEqual(
                (self.repo / name).read_bytes(), (out / name).read_bytes(), name
            )
        self.assertEqual(
            profiles.verify(self.repo, out, profiles.GNU_PROFILE, digest), record
        )

    def test_unknown_profile_and_toolchain_drift_are_refused(self):
        for profile in (
            "",
            "native",
            "seed-only",
            "skip-gaussian",
            "native-closed-v1",
            "native-closed-v3",
            "full-selfhost-gnu-v1",
        ):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                profiles.selected_lock(self.raw_lock, profile)
        variants = [self.raw_lock + b"\n"]
        for mutate in (
            lambda x: x["modules"].reverse(),
            lambda x: x["modules"].remove("ndu_pareto"),
            lambda x: x["entry_profiles"].update(gaussian_pairwise_frame="unknown"),
            lambda x: x["entry_profiles"].update(gaussian_pairwise_forecast="unknown"),
            lambda x: x.update(gaussian_pairwise_allocator_profile="unknown"),
            lambda x: x.update(extra_allocator_profile="unknown"),
            lambda x: x.update(revision="0" * 40),
        ):
            changed = copy.deepcopy(self.lock)
            mutate(changed)
            variants.append(profiles.canonical(changed))
        for raw in variants:
            with self.subTest(sha=profiles.sha(raw)), self.assertRaises(ValueError):
                profiles.selected_lock(raw, profiles.NATIVE_PROFILE)

    def test_reused_partial_in_checkout_and_linked_destinations_are_refused(self):
        out, _, _ = self.prepare()
        previous = (out / profiles.MANIFEST).read_bytes()
        partial = self.area / "partial"
        partial.mkdir()
        (partial / "retained").write_bytes(b"never overwrite")
        link = self.area / "link"
        link.symlink_to(partial, target_is_directory=True)
        for target in (out, partial, self.repo / "inside", link, link / "child"):
            with (
                self.subTest(path=str(target)),
                self.assertRaises((ValueError, OSError)),
            ):
                profiles.prepare(self.repo, target, profiles.NATIVE_PROFILE)
        self.assertEqual((out / profiles.MANIFEST).read_bytes(), previous)
        self.assertEqual((partial / "retained").read_bytes(), b"never overwrite")
        self.assertFalse((partial / "child").exists())

    def test_source_content_mode_and_committed_tuple_drift_are_refused(self):
        out, _, digest = self.prepare()
        source = self.repo / "hia/ndu_pareto.hepta"
        original = source.read_bytes()
        source.write_bytes(original + b"changed")
        with self.assertRaises(ValueError):
            profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, digest)
        source.write_bytes(original)
        source.chmod(0o755)
        with self.assertRaises(ValueError):
            profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, digest)
        source.chmod(0o644)
        source.write_bytes(original + b"committed change")
        self.commit()
        with self.assertRaisesRegex(ValueError, "current source tuple"):
            profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, digest)

    def test_missing_and_wrong_owned_source_refuse_before_creating_output(self):
        for name in profiles.OWNED_MODULES:
            path = self.repo / "hia" / (name + ".hepta")
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            self.commit()
            with self.subTest(module=name), self.assertRaises(ValueError):
                profiles.prepare(
                    self.repo, self.area / "absent", profiles.NATIVE_PROFILE
                )
            self.assertFalse((self.area / "absent").exists())
            path.write_bytes(original)
            self.commit()
        self.run_git("rm", "-q", "hia/ndu_pareto.hepta")
        self.run_git("commit", "-qm", "Missing registered fixture")
        with self.assertRaisesRegex(ValueError, "missing registered"):
            profiles.prepare(self.repo, self.area / "absent", profiles.NATIVE_PROFILE)
        self.assertFalse((self.area / "absent").exists())

    def test_output_partial_extra_mutated_and_wrong_mode_are_refused(self):
        out, _, digest = self.prepare()
        path = out / "hia/ndu_pareto.hepta"
        raw = path.read_bytes()
        for kind in ("missing", "extra", "bytes", "mode", "symlink", "hardlink"):
            if kind == "missing":
                path.unlink()
            elif kind == "extra":
                (out / "unexpected").write_bytes(b"unexpected")
            elif kind == "bytes":
                path.write_bytes(raw + b"changed")
            elif kind == "mode":
                path.chmod(0o755)
            elif kind == "symlink":
                path.unlink()
                path.symlink_to(self.repo / "hia/ndu_pareto.hepta")
            else:
                path.unlink()
                os.link(self.repo / "hia/ndu_pareto.hepta", path)
            with self.subTest(kind=kind), self.assertRaises((ValueError, OSError)):
                profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, digest)
            if path.exists() or path.is_symlink():
                path.unlink()
            path.write_bytes(raw)
            path.chmod(0o644)
            (out / "unexpected").unlink(missing_ok=True)

    def test_manifest_hash_profile_and_qualification_type_drift_are_refused(self):
        out, record, digest = self.prepare()
        with self.assertRaisesRegex(ValueError, "manifest identity"):
            profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, "0" * 64)
        with self.assertRaisesRegex(ValueError, "current source tuple"):
            profiles.verify(self.repo, out, profiles.GNU_PROFILE, digest)
        changed = copy.deepcopy(record)
        changed["whole_native_delivery_qualified"] = 0
        raw = profiles.canonical(changed)
        (out / profiles.MANIFEST).write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "current source tuple"):
            profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, profiles.sha(raw))

    def test_json_duplicate_nonfinite_and_invalid_manifest_hash_are_refused(self):
        for raw in (b'{"profile":"x","profile":"y"}', b'{"v":NaN}', b'{"v":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                profiles.decode(raw)
        out, _, _ = self.prepare()
        for digest in ("", "A" * 64, "0" * 63, "0" * 65):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                profiles.verify(self.repo, out, profiles.NATIVE_PROFILE, digest)

    def test_build_binding_refuses_wrong_route_partial_inventory_and_version_drift(
        self,
    ):
        out, record, _ = self.prepare()
        artifacts = self.area / "synthetic-binding-only"
        artifacts.mkdir()
        lock = profiles.decode((out / "hia/toolchain.json").read_bytes())
        build = {
            "schema": "codex.hia.native-build.v6",
            "status": "built",
            "compiler_fixed_point": True,
            "build_mode": record["expected_build_mode"],
            "toolchain": lock,
            "toolchain_lock_sha256": record["selected_toolchain"]["sha256"],
            "compiler_sha256": lock["bootstrap_sha256"],
            "build_driver_sha256": record["source"]["files"]["hia/build.py"]["sha256"],
            "modules": dict.fromkeys(record["modules"], {}),
            "platform_components": dict.fromkeys(record["platform_components"], {}),
            "archive_backend": "native-hia-ar-v1",
            "object_naming": "native-hia-elf-name-v2",
            "shared_linking": "native-hia-elf-shared-stream-v1",
            "source_package_framing": "native-hia-source-package-layout-v1",
        }
        # This only tests source binding. No synthetic fixture is a native receipt.
        (artifacts / "build.json").write_text(json.dumps(build) + "\n")
        profiles.verify_build(out, record, artifacts)
        changes = [
            lambda x: x.update(schema="codex.hia.native-build.v1"),
            lambda x: x.update(build_mode="native-selfhost"),
            lambda x: x.update(status="failed"),
            lambda x: x.update(compiler_fixed_point=1),
            lambda x: x.update(toolchain_lock_sha256="0" * 64),
            lambda x: x.update(compiler_sha256="0" * 64),
            lambda x: x.update(build_driver_sha256="0" * 64),
            lambda x: x["modules"].pop("ndu_pareto"),
            lambda x: x["platform_components"].pop("fd_sync"),
            lambda x: x["modules"].update(gaussian_pairwise_frame={}),
            lambda x: x.update(object_naming="gnu-objcopy-f0"),
            lambda x: x.update(
                gaussian_pairwise_allocator_profile=profiles.OWNED_PROFILE
            ),
        ]
        for index, change in enumerate(changes):
            changed = copy.deepcopy(build)
            change(changed)
            (artifacts / "build.json").write_text(json.dumps(changed) + "\n")
            with self.subTest(case=index), self.assertRaises(ValueError):
                profiles.verify_build(out, record, artifacts)


if __name__ == "__main__":
    unittest.main()
