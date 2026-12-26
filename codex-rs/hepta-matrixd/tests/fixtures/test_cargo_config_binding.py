"""Normal fixture regressions for the runner's actual Cargo configuration guard."""

import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest


FIXTURES = Path(__file__).resolve().parent
RUNNER = FIXTURES / "run-hermetic-synapse.sh"


def function_body(source, name):
    matches = re.findall(r"(?ms)^" + re.escape(name) + r"\(\) \{\n.*?^\}\n", source)
    if len(matches) != 1:
        raise AssertionError(f"expected exactly one {name} function")
    return matches[0]


class CargoConfigBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.root = self.directory / "candidate"
        self.root.mkdir()
        self.tools = {}
        for name in ("bash", "git", "dirname", "basename", "openssl", "awk"):
            path = shutil.which(name)
            if path is None:
                raise AssertionError(f"required fixture tool is absent: {name}")
            self.tools[name] = str(Path(path).resolve())
        self.environment = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": str(self.directory),
            "LANG": "C",
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_OPTIONAL_LOCKS": "0",
        }
        self.run_git("init", "--quiet")
        self.contents = {
            ".cargo/config.toml": b'[env]\nBOUND_ROOT = "one"\n',
            "codex-rs/.cargo/config.toml": b"[build]\njobs = 1\n",
        }
        for relative, content in self.contents.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.run_git("add", "--", *self.contents)
        source = RUNNER.read_text()
        self.functions = function_body(source, "sha256_file") + function_body(
            source, "verify_bound_cargo_configs"
        )

    def run_git(self, *args):
        subprocess.run(
            [self.tools["git"], "-C", str(self.root), *args],
            env=self.environment,
            check=True,
            capture_output=True,
        )

    def verify(self, expected):
        values = {
            "source_root": str(self.root),
            "cargo_config": str(self.root / "codex-rs/.cargo/config.toml"),
            "root_cargo_config": str(self.root / ".cargo/config.toml"),
            "cargo_config_sha256": hashlib.sha256(
                self.contents["codex-rs/.cargo/config.toml"]
            ).hexdigest(),
            "root_cargo_config_sha256": hashlib.sha256(
                self.contents[".cargo/config.toml"]
            ).hexdigest(),
        }
        values.update({name + "_bin": self.tools[name] for name in ("dirname", "basename", "openssl", "awk")})
        script = "set -euo pipefail\n"
        script += "".join(f"{key}={shlex.quote(value)}\n" for key, value in values.items())
        script += f"runner_git=({shlex.quote(self.tools['git'])})\n"
        script += self.functions + "verify_bound_cargo_configs\n"
        result = subprocess.run(
            [self.tools["bash"], "-c", script],
            cwd=self.root,
            env=self.environment,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_both_tracked_configs_and_each_digest_are_required(self):
        self.verify(0)
        for relative, content in self.contents.items():
            with self.subTest(relative=relative):
                path = self.root / relative
                path.write_bytes(b'[env]\nCHANGED = "yes"\n')
                self.verify(65)
                path.write_bytes(content)
                self.verify(0)
                path.unlink()
                self.verify(65)
                path.write_bytes(content)
        self.run_git("update-index", "--force-remove", "--", ".cargo/config.toml")
        self.verify(65)
        self.run_git("add", "--", ".cargo/config.toml")
        self.verify(0)

    def test_extra_configs_and_file_or_parent_links_are_rejected(self):
        paths = [
            self.root / ".cargo/config",
            self.root / "codex-rs/.cargo/config",
            self.directory / ".cargo/config",
            self.directory / ".cargo/config.toml",
        ]
        for path in paths:
            with self.subTest(path=path.name):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'[env]\nUNBOUND = "yes"\n')
                self.verify(65)
                path.unlink()
                self.verify(0)
        root_config = self.root / ".cargo/config.toml"
        other = self.directory / "same-bytes.toml"
        other.write_bytes(self.contents[".cargo/config.toml"])
        root_config.unlink()
        root_config.symlink_to(other)
        self.verify(65)
        root_config.unlink()
        root_config.write_bytes(self.contents[".cargo/config.toml"])
        self.verify(0)
        directory = self.root / ".cargo"
        moved = self.directory / "outside-cargo"
        directory.rename(moved)
        directory.symlink_to(moved, target_is_directory=True)
        self.verify(65)
        directory.unlink()
        moved.rename(directory)
        self.verify(0)



if __name__ == "__main__":
    unittest.main()
