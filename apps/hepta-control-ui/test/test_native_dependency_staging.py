"""Check the real desktop stage with restored dependency and include paths.

These tests exercise owned filesystem staging only. They do not execute Cargo,
the SDK, a window server, or an accessibility service.
"""
import importlib.util
from pathlib import Path
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("desktop_dependencies", ROOT / "tools/run-desktop.py")
desktop = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(desktop)


class DesktopDependencyStagingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "apps/hepta-control-ui/rust"
        self.source.mkdir(parents=True)
        self.manifest = (ROOT / "rust/Cargo.toml").read_bytes()
        self.lock = b"unchanged fixture lock\n"
        (self.source / "Cargo.toml").write_bytes(self.manifest)
        (self.source / "Cargo.lock").write_bytes(self.lock)
        for member in ("core", "web", "robrix-ui"):
            directory = self.source / member / "src"
            directory.mkdir(parents=True)
            (directory / "lib.rs").write_text("// original member fixture\n")
        self.parsed = tomllib.loads(self.manifest.decode())
        self.dependencies = {}
        for package, entry in self.parsed["patch"]["crates-io"].items():
            directory = (self.source / entry["path"]).resolve()
            directory.mkdir(parents=True)
            (directory / "Cargo.toml").write_text(
                '[package]\nname = "' + package + '"\nversion = "0.0.0"\n'
            )
            self.dependencies[package] = directory
        self.shared = self.root / "apps/hepta-ui-shared"
        self.shared.mkdir()
        for name in ("chat.rs", "chat_transport.rs"):
            (self.shared / name).write_bytes(("original " + name).encode())
        self.native = self.root / "apps/hepta-native/resources"
        self.native.mkdir(parents=True)
        self.resource_names = (
            "NATIVE-ASSETS.json",
            "NATIVE-DEPENDENCIES.json",
            "NATIVE-SDK-PATCH.json",
        )
        for name in self.resource_names:
            (self.native / name).write_bytes(("original " + name).encode())

    def prepare(self, *, offline, install):
        self.assertTrue(offline)
        install.mkdir(parents=True)
        (install / "font.otf").write_bytes(b"verified font fixture")

    def check_includes(self, staged):
        owner = staged.parents[2]
        for name in ("chat.rs", "chat_transport.rs"):
            included = staged / "core/src/../../../../hepta-ui-shared" / name
            self.assertTrue(included.resolve().is_relative_to(owner.resolve()))
            self.assertEqual(included.read_bytes(), (self.shared / name).read_bytes())
        for name in self.resource_names:
            included = staged / "robrix-ui/../../../hepta-native/resources" / name
            self.assertTrue(included.resolve().is_relative_to(owner.resolve()))
            self.assertEqual(included.read_bytes(), (self.native / name).read_bytes())
        return owner

    def test_stages_bind_original_dependencies_and_own_all_relative_include_files(self):
        with desktop.staged_workspace(self.source, self.prepare) as first:
            first_owner = self.check_includes(first)
            generated = tomllib.loads((first / "Cargo.toml").read_text())
            for package, entry in generated["patch"]["crates-io"].items():
                path = Path(entry["path"])
                self.assertTrue(path.is_absolute())
                self.assertEqual(path.resolve(), self.dependencies[package])
                identity = tomllib.loads((path / "Cargo.toml").read_text())
                self.assertEqual(identity["package"]["name"], package)
                entry["path"] = self.parsed["patch"]["crates-io"][package]["path"]
            self.assertEqual(generated, self.parsed)
            self.assertEqual((first / "Cargo.lock").read_bytes(), self.lock)
            with desktop.staged_workspace(self.source, self.prepare) as second:
                second_owner = self.check_includes(second)
                self.assertNotEqual(first_owner, second_owner)
                self.assertTrue(first_owner.exists())
                self.assertTrue(second_owner.exists())
            self.assertFalse(second_owner.exists())
            self.check_includes(first)
            self.assertEqual((first / "Cargo.lock").read_bytes(), self.lock)
        self.assertFalse(first_owner.exists())
        self.assertEqual((self.source / "Cargo.toml").read_bytes(), self.manifest)
        self.assertEqual((self.source / "Cargo.lock").read_bytes(), self.lock)
        for name in ("chat.rs", "chat_transport.rs"):
            self.assertEqual((self.shared / name).read_bytes(), ("original " + name).encode())

    def test_failed_preparation_cleans_only_its_owned_dependency_stage(self):
        survivor = self.source / "target/existing-preview/owner"
        survivor.parent.mkdir(parents=True)
        survivor.write_bytes(b"other invocation")
        def fail_prepare(*, offline, install):
            self.assertTrue(offline)
            raise OSError("font preparation failed")
        with self.assertRaisesRegex(OSError, "font preparation failed"):
            with desktop.staged_workspace(self.source, fail_prepare):
                self.fail("failed preparation must not publish a stage")
        self.assertEqual(survivor.read_bytes(), b"other invocation")
        self.assertEqual(list((self.source / "target").glob("desktop-font-workspace-*")), [])
        self.assertEqual((self.source / "Cargo.toml").read_bytes(), self.manifest)
        self.assertEqual((self.source / "Cargo.lock").read_bytes(), self.lock)
        for name in ("chat.rs", "chat_transport.rs"):
            self.assertEqual((self.shared / name).read_bytes(), ("original " + name).encode())


if __name__ == "__main__":
    unittest.main()
