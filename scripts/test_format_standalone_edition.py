"""Check standalone Rust edition selection with ordinary Rust fixtures."""

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "standalone_edition_format_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)


class StandaloneRustEditionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.patcher = patch.object(FMT, "REPO_ROOT", self.root)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def format(self, relative, *, check):
        command = FMT.rust_file_command(relative, check=check)
        result = subprocess.run(
            command.args,
            cwd=command.cwd,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return command

    def test_unowned_rust_2024_formats_and_checks_without_touching_neighbor(self):
        source = self.write(
            "examples/standalone.rs",
            'fn main(){let number=Some(7);if let Some(number)=number && number>0 '
            '{println!("{number}");}}\n',
        )
        neighbor = self.write("examples/neighbor.rs", "fn untouched(){ }\n")
        neighbor_before = neighbor.read_bytes()
        command = self.format("examples/standalone.rs", check=False)
        self.assertEqual(command.args[command.args.index("--edition") + 1], "2024")
        self.assertNotIn("--config-path", command.args)
        self.assertEqual(command.cwd, source.parent)
        formatted = source.read_bytes()
        self.format("examples/standalone.rs", check=True)
        self.assertEqual(source.read_bytes(), formatted)
        self.assertEqual(neighbor.read_bytes(), neighbor_before)

    def test_nearest_config_without_edition_uses_repository_default(self):
        self.write("rustfmt.toml", 'edition = "2018"\n')
        config = self.write("examples/rustfmt.toml", "max_width = 88\n")
        self.write(
            "examples/standalone.rs",
            "fn main(){if let Some(number)=Some(7) && number>0 {}}\n",
        )
        command = self.format("examples/standalone.rs", check=False)
        self.assertEqual(command.args[command.args.index("--edition") + 1], "2024")
        self.assertEqual(
            command.args[command.args.index("--config-path") + 1], str(config)
        )
        self.format("examples/standalone.rs", check=True)

    def test_explicit_standalone_2021_configuration_keeps_its_edition(self):
        config = self.write("examples/rustfmt.toml", 'edition = "2021"\n')
        self.write("examples/standalone.rs", "fn gen() {}\n")
        command = self.format("examples/standalone.rs", check=True)
        self.assertEqual(command.args[command.args.index("--edition") + 1], "2021")
        self.assertEqual(
            command.args[command.args.index("--config-path") + 1], str(config)
        )

    def test_cargo_owner_keeps_priority_over_standalone_configuration(self):
        self.write(
            "crate/Cargo.toml", '[package]\nname="fixture"\nedition="2021"\n'
        )
        self.write("crate/src/rustfmt.toml", 'edition = "2024"\n')
        self.write("crate/src/example.rs", "fn gen() {}\n")
        command = self.format("crate/src/example.rs", check=True)
        self.assertEqual(command.args[command.args.index("--edition") + 1], "2021")
        self.assertNotIn("--config-path", command.args)
        self.assertEqual(command.cwd, self.root / "crate")


if __name__ == "__main__":
    unittest.main()
