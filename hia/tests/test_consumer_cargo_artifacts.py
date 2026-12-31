"""Exercise invocation-bound library selection in a shared Cargo target."""

import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from consumer_cargo_artifacts import REGISTRY, select_libraries


class ConsumerCargoArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name).resolve()
        self.original = self.work / "original"
        self.types = self.original / "frozen-types"
        (self.types / "src").mkdir(parents=True)
        fixture = Path(__file__).parent / "fixtures/context_v1_selection"
        for source, target in (("oracle.Cargo.toml", self.original / "Cargo.toml"),
                               ("oracle.Cargo.lock", self.original / "Cargo.lock"),
                               ("oracle-types.Cargo.toml", self.types / "Cargo.toml")):
            shutil.copyfile(fixture / source, target)
        (self.types / "src/lib.rs").write_text("pub struct Frozen;\n")
        self.target = self.work / "shared-target"
        self.deps = self.target / "debug/deps"
        self.deps.mkdir(parents=True)
        self.stdout = self.work / "build.stdout"
        self.build = {"argv": ["cargo", "build", "--locked",
                               "--message-format=json-render-diagnostics",
                               "--manifest-path", str(self.original / "Cargo.toml"),
                               "--target-dir", str(self.target)],
                      "exit_code": 0, "stdout": str(self.stdout)}
        self.inputs = {}

    def artifact(self, name="sha2", suffix="current", *, features=None,
                 version=None, package_root=None, fresh=False):
        package = "codex-hepta-types" if name == "codex_hepta_types" else name
        version = version or {"sha2": "0.10.9", "serde_json": "1.0.157",
                              "codex_hepta_types": "0.0.0"}[name]
        if name == "codex_hepta_types":
            root = package_root or self.types
            package_id = "path+" + root.as_uri() + "#" + package + "@" + version
            wanted_features = ["default"]
        else:
            root = package_root or self.work / "registry" / (package + "-" + version)
            package_id = REGISTRY + "#" + package + "@" + version
            wanted_features = ["default", "std"]
        if not root.exists():
            (root / "src").mkdir(parents=True)
            (root / "Cargo.toml").write_text(
                f'[package]\nname = "{package}"\nversion = "{version}"\n')
            (root / "src/lib.rs").write_text("pub struct Dependency;\n")
        library = self.deps / f"lib{name}-{suffix}.rlib"
        library.write_bytes(b"!<arch>\n" + suffix.encode())
        event = {"reason": "compiler-artifact", "package_id": package_id,
                 "manifest_path": str(root / "Cargo.toml"),
                 "target": {"name": name, "kind": ["lib"], "crate_types": ["lib"],
                            "src_path": str(root / "src/lib.rs")},
                 "profile": {"test": False}, "features": features or wanted_features,
                 "filenames": [str(library)], "executable": None, "fresh": fresh}
        return event, library

    def emit(self, *events, success=True):
        rows = [*events, {"reason": "build-finished", "success": success}]
        self.stdout.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def select(self, *names):
        return select_libraries(self.build, self.original, self.deps, names, self.inputs,
                                "ambiguous dependency: {name}")

    def test_ignores_other_build_and_stale_files_in_shared_target(self):
        wanted, library = self.artifact()
        _, stale = self.artifact(suffix="stale")
        other, _ = self.artifact(version="0.10.8", suffix="other-version")
        self.emit(other, wanted)
        self.assertEqual(self.select("sha2"), {"sha2": library})
        self.assertNotIn(str(stale), self.inputs)
        self.assertEqual(self.build["selected_libraries"]["sha2"]["event"], wanted)
        self.assertEqual(self.inputs[str(self.stdout)],
                         hashlib.sha256(self.stdout.read_bytes()).hexdigest())

    def test_same_package_with_different_features_is_not_the_requested_build(self):
        other, _ = self.artifact(suffix="other-features", features=["default", "oid", "std"])
        wanted, library = self.artifact()
        self.emit(other, wanted)
        self.assertEqual(self.select("sha2"), {"sha2": library})

    def test_feature_order_does_not_change_the_exact_feature_set(self):
        wanted, library = self.artifact(features=["std", "default"])
        self.emit(wanted)
        self.assertEqual(self.select("sha2"), {"sha2": library})

    def test_wrong_registry_source_cannot_replace_the_locked_package(self):
        other, _ = self.artifact()
        other["package_id"] = "registry+https://example.invalid/index#sha2@0.10.9"
        self.emit(other)
        with self.assertRaisesRegex(RuntimeError, "ambiguous dependency: sha2"):
            self.select("sha2")

    def test_local_same_name_package_is_bound_to_exact_frozen_source(self):
        other_root = self.work / "another-consumer/frozen-types"
        other, _ = self.artifact("codex_hepta_types", "other", package_root=other_root)
        wanted, library = self.artifact("codex_hepta_types")
        self.emit(other, wanted)
        self.assertEqual(self.select("codex_hepta_types"), {"codex_hepta_types": library})

    def test_duplicate_matching_builds_are_rejected(self):
        first, _ = self.artifact(suffix="first")
        second, _ = self.artifact(suffix="second", fresh=True)
        self.emit(first, second)
        with self.assertRaisesRegex(RuntimeError, "ambiguous dependency: sha2"):
            self.select("sha2")

    def test_stale_library_cannot_replace_missing_current_artifact(self):
        self.artifact(suffix="stale")
        self.emit()
        with self.assertRaisesRegex(RuntimeError, "ambiguous dependency: sha2"):
            self.select("sha2")

    def test_wrong_features_cannot_replace_expected_library(self):
        other, _ = self.artifact(features=["std"])
        self.emit(other)
        with self.assertRaisesRegex(RuntimeError, "ambiguous dependency: sha2"):
            self.select("sha2")

    def test_fresh_and_compiled_artifacts_are_both_admitted(self):
        for fresh in (False, True):
            with self.subTest(fresh=fresh):
                event, library = self.artifact(fresh=fresh)
                self.emit(event)
                self.inputs = {}
                self.build.pop("selected_libraries", None)
                self.assertEqual(self.select("sha2"), {"sha2": library})

    def test_one_event_with_two_libraries_is_rejected(self):
        event, _ = self.artifact()
        _, extra = self.artifact(suffix="extra")
        event["filenames"].append(str(extra))
        self.emit(event)
        with self.assertRaisesRegex(RuntimeError, "ambiguous dependency: sha2"):
            self.select("sha2")

    def test_wrong_package_manifest_is_rejected(self):
        event, _ = self.artifact("codex_hepta_types")
        other, _ = self.artifact("codex_hepta_types", "other",
                                 package_root=self.work / "other/frozen-types")
        event["manifest_path"] = other["manifest_path"]
        self.emit(event)
        with self.assertRaisesRegex(RuntimeError, "another frozen primitive source"):
            self.select("codex_hepta_types")

    def test_target_source_and_profile_must_match(self):
        event, _ = self.artifact()
        foreign = self.work / "foreign.rs"
        foreign.write_text("pub struct Foreign;\n")
        mutations = [("target", "src_path", str(foreign)),
                     ("target", "kind", ["custom-build"]),
                     ("target", "crate_types", ["proc-macro"]),
                     ("profile", "test", True)]
        for section, key, value in mutations:
            with self.subTest(section=section, key=key):
                altered = copy.deepcopy(event)
                altered[section][key] = value
                self.emit(altered)
                self.inputs = {}
                with self.assertRaises(RuntimeError):
                    self.select("sha2")

    def test_library_outside_this_target_is_rejected(self):
        event, library = self.artifact()
        outside = self.work / library.name
        library.rename(outside)
        event["filenames"] = [str(outside)]
        self.emit(event)
        with self.assertRaisesRegex(RuntimeError, "outside this build"):
            self.select("sha2")

    def test_lock_and_actual_manifest_identity_must_agree(self):
        event, _ = self.artifact()
        manifest = Path(event["manifest_path"])
        manifest.write_text('[package]\nname = "sha2"\nversion = "0.10.8"\n')
        self.emit(event)
        with self.assertRaisesRegex(RuntimeError, "does not match the locked package"):
            self.select("sha2")

    def test_incomplete_or_failed_build_is_rejected(self):
        event, _ = self.artifact()
        for rows in ([event], [event, {"reason": "build-finished", "success": False}],
                     [{"reason": "build-finished", "success": True}, event]):
            with self.subTest(rows=rows):
                self.stdout.write_text("".join(json.dumps(row) + "\n" for row in rows))
                self.inputs = {}
                with self.assertRaises(RuntimeError):
                    self.select("sha2")

    def test_command_from_another_consumer_is_rejected(self):
        event, _ = self.artifact()
        self.emit(event)
        other = self.work / "other/Cargo.toml"
        other.parent.mkdir()
        other.write_bytes((self.original / "Cargo.toml").read_bytes())
        self.build["argv"][self.build["argv"].index("--manifest-path") + 1] = str(other)
        with self.assertRaisesRegex(RuntimeError, "another consumer or target"):
            self.select("sha2")

    def test_selected_library_mutation_is_rejected_on_recheck(self):
        event, library = self.artifact()
        self.emit(event)
        self.select("sha2")
        library.write_bytes(b"!<arch>\nchanged")
        with self.assertRaisesRegex(RuntimeError, "input changed"):
            self.select("sha2")

    def test_multiple_required_libraries_keep_their_complete_bindings(self):
        sha2, first = self.artifact()
        serde, second = self.artifact("serde_json")
        self.emit(sha2, serde)
        self.assertEqual(self.select("sha2", "serde_json"),
                         {"sha2": first, "serde_json": second})
        self.assertEqual({name: row["event"] for name, row in
                          self.build["selected_libraries"].items()},
                         {"sha2": sha2, "serde_json": serde})


if __name__ == "__main__":
    unittest.main()
