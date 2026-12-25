import tempfile
from pathlib import Path
import tomllib
import unittest

from build_group_native import production_closure, without_dev_dependencies


class NativeBuildSourceClosureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve()
        for crate in ("hepta-types", "hepta-contracts", "hepta-ndu"):
            self.manifest(crate, f'[package]\nname = "{crate}"\nversion = "0.0.0"\n')

    def manifest(self, crate, text):
        path = self.repo / "codex-rs" / crate / "Cargo.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_windows_target_retains_transitive_workspace_and_build_paths(self):
        self.manifest("hepta-contracts", '''
[target.'cfg(windows)'.dependencies]
path-util = { workspace = true }
[dev-dependencies]
dev-only = { path = "../unavailable-test-fixture" }
''')
        self.manifest("utils/path-util", '''
[dependencies]
absolute-path = { workspace = true }
[build-dependencies]
source-generator = { path = "../source-generator" }
''')
        self.manifest("utils/absolute-path", '[dependencies]\nsha2 = { workspace = true }\n')
        self.manifest("utils/source-generator", '[package]\nname = "source-generator"\n')
        crates, dependencies = production_closure(self.repo, {"dependencies": {
            "path-util": {"path": "utils/path-util"},
            "absolute-path": {"path": "utils/absolute-path"},
            "sha2": "0.10",
        }})
        self.assertEqual(crates, ["hepta-contracts", "hepta-ndu", "hepta-types",
                                  "utils/absolute-path", "utils/path-util", "utils/source-generator"])
        self.assertEqual(dependencies, ["absolute-path", "path-util", "sha2"])

    def test_dev_pruning_preserves_trailing_library_and_target_tables(self):
        source = '''[package]
name = "fixture"
[dev-dependencies]
test-helper = "1"
[lib]
doctest = false
[target.'cfg(windows)'.dependencies]
native = { workspace = true }
[target.'cfg(windows)'.dev-dependencies]
test-native = "2"
[features]
default = []
'''
        cleaned = without_dev_dependencies(source)
        self.assertIn("[lib]\ndoctest = false\n", cleaned)
        self.assertEqual(tomllib.loads(cleaned), {
            "package": {"name": "fixture"}, "lib": {"doctest": False},
            "target": {"cfg(windows)": {"dependencies": {"native": {"workspace": True}}}},
            "features": {"default": []},
        })

    def test_production_path_outside_source_tree_is_rejected(self):
        outside = self.repo / "outside"
        outside.mkdir()
        (outside / "Cargo.toml").write_text('[package]\nname = "outside"\n')
        self.manifest("hepta-types", '[dependencies]\nexternal = { path = "../../outside" }\n')
        with self.assertRaisesRegex(ValueError, "outside codex-rs"):
            production_closure(self.repo, {"dependencies": {}})

    def test_symlinked_production_crate_is_rejected_before_copying(self):
        actual = self.manifest("utils/actual", '[package]\nname = "actual"\n').parent
        (actual.parent / "linked").symlink_to(actual, target_is_directory=True)
        self.manifest("hepta-types", '[dependencies]\nlinked = { path = "../utils/linked" }\n')
        with self.assertRaisesRegex(ValueError, "symlink source dependency"):
            production_closure(self.repo, {"dependencies": {}})


class NativeBuildWorkspacePatchTests(unittest.TestCase):
    setUp = NativeBuildSourceClosureTests.setUp
    manifest = NativeBuildSourceClosureTests.manifest

    def test_no_opt_in_keeps_the_original_production_closure(self):
        from build_group_native import workspace_path_patches
        root = {"workspace": {"dependencies": {}},
                "patch": {"crates-io": {"unused": {"git": "https://unused.invalid/repo"}}}}
        selected, paths = workspace_path_patches(self.repo, root, [])
        self.assertEqual((selected, paths), ({}, []))
        self.assertEqual(
            production_closure(self.repo, root["workspace"]),
            production_closure(self.repo, root["workspace"], patch_paths=paths),
        )

    def test_exact_local_patch_and_its_production_dependencies_are_retained(self):
        from build_group_native import workspace_path_patches
        self.manifest("third_party/getrandom", """
[package]
name = "getrandom"
version = "0.2.17"
[dependencies]
patch-support = { path = "../../utils/patch-support" }
""")
        self.manifest("utils/patch-support", '[package]\nname = "patch-support"\n')
        declaration = {"path": "third_party/getrandom"}
        root = {"workspace": {"dependencies": {}},
                "patch": {"crates-io": {"getrandom": declaration}}}
        selected, paths = workspace_path_patches(self.repo, root, ["getrandom"])
        self.assertEqual(selected, {"getrandom": {"path": "third_party/getrandom"}})
        self.assertIsNot(selected["getrandom"], declaration)
        self.assertEqual(paths, ["third_party/getrandom"])
        crates, inherited = production_closure(self.repo, root["workspace"], patch_paths=paths)
        self.assertEqual(crates, [
            "hepta-contracts", "hepta-ndu", "hepta-types",
            "third_party/getrandom", "utils/patch-support",
        ])
        self.assertEqual(inherited, [])

    def test_missing_remote_or_nonexact_patch_is_rejected(self):
        from build_group_native import workspace_path_patches
        for declaration in (None, "0.2", {"git": "https://unused.invalid/repo"},
                            {"path": "third_party/getrandom", "version": "0.2"}):
            root = {"patch": {"crates-io": {"getrandom": declaration}}}
            with self.subTest(declaration=declaration):
                with self.assertRaisesRegex(ValueError, "exact local workspace patch required"):
                    workspace_path_patches(self.repo, root, ["getrandom"])

    def test_patch_cannot_escape_the_frozen_source_tree(self):
        from build_group_native import workspace_path_patches
        for relative in ("../outside", str(self.repo.parent)):
            root = {"patch": {"crates-io": {"getrandom": {"path": relative}}}}
            with self.subTest(relative=relative):
                with self.assertRaisesRegex(ValueError, "must stay inside codex-rs"):
                    workspace_path_patches(self.repo, root, ["getrandom"])

    def test_symlinked_patch_directory_is_rejected(self):
        from build_group_native import workspace_path_patches
        actual = self.manifest("third_party/actual", '[package]\nname = "getrandom"\n').parent
        (actual.parent / "linked").symlink_to(actual, target_is_directory=True)
        root = {"patch": {"crates-io": {"getrandom": {"path": "third_party/linked"}}}}
        with self.assertRaisesRegex(ValueError, "symlink workspace patch rejected"):
            workspace_path_patches(self.repo, root, ["getrandom"])

    def test_package_name_and_regular_manifest_are_required(self):
        from build_group_native import workspace_path_patches
        path = self.manifest("third_party/getrandom", '[package]\nname = "different"\n')
        root = {"patch": {"crates-io": {"getrandom": {"path": "third_party/getrandom"}}}}
        with self.assertRaisesRegex(ValueError, "package name mismatch"):
            workspace_path_patches(self.repo, root, ["getrandom"])
        outside = self.repo / "real-manifest.toml"
        outside.write_text('[package]\nname = "getrandom"\n')
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "regular workspace patch manifest required"):
            workspace_path_patches(self.repo, root, ["getrandom"])

    def test_duplicate_patch_selection_is_rejected(self):
        from build_group_native import workspace_path_patches
        with self.assertRaisesRegex(ValueError, "duplicate workspace patch requested"):
            workspace_path_patches(self.repo, {}, ["getrandom", "getrandom"])


class NativeBuildEmptyTargetTableTests(unittest.TestCase):
    def test_dev_only_target_retains_its_exact_empty_parent(self):
        source = """[package]
name = "fixture"
[target.'cfg(unix)'.dev-dependencies]
tokio = { version = "1", features = ["macros"] }
"""
        cleaned = without_dev_dependencies(source)
        self.assertEqual(tomllib.loads(cleaned), {
            "package": {"name": "fixture"},
            "target": {"cfg(unix)": {}},
        })
        self.assertNotIn("dev-dependencies", cleaned)
        self.assertIn('[package]\nname = "fixture"\n', cleaned)

    def test_quoted_dev_only_target_parents_keep_production_tables(self):
        source = """[package]
name = "fixture"
[target.'cfg(all(unix, target_env = "gnu"))'.dev-dependencies]
helper = "1"
[target.'a.b'.dev-dependencies.fixture]
version = "2"
[features]
default = []
[target.'cfg(windows)'.build-dependencies]
native = { version = "3" }
"""
        self.assertEqual(tomllib.loads(without_dev_dependencies(source)), {
            "package": {"name": "fixture"},
            "target": {
                'cfg(all(unix, target_env = "gnu"))': {},
                "a.b": {},
                "cfg(windows)": {"build-dependencies": {"native": {"version": "3"}}},
            },
            "features": {"default": []},
        })

    def test_the_complete_semantic_guard_still_rejects_production_loss(self):
        source = """[package]
name = "fixture"
[target.'cfg(feature = "x.dev-dependencies")'.dependencies]
production = { version = "1" }
"""
        with self.assertRaisesRegex(ValueError, "changed production manifest semantics"):
            without_dev_dependencies(source)


if __name__ == "__main__":
    unittest.main()
