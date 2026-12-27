"""Build the native projection experiment in a new directory outside the workspace."""

import json
from pathlib import Path
import shutil
import subprocess
import sys


def build(repo, output):
    rs = repo.resolve() / "codex-rs"
    directory = output.resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    shutil.copyfile(rs / "Cargo.lock", directory / "Cargo.lock")
    shutil.copyfile(Path(__file__).with_name("crema_stem.rs"), directory / "crema_stem.rs")
    manifest = directory / "Cargo.toml"
    manifest.write_text(
        '[workspace]\n[package]\nname="crema-stem"\nversion="0.1.0"\nedition="2024"\n'
        '[[bin]]\nname="crema-stem"\npath="crema_stem.rs"\n[dependencies]\n'
        + "".join(f'codex-{name}={{path={json.dumps(str(rs/name))}}}\n'
                  for name in ("hepta-neuron", "hepta-types")))
    subprocess.run(["cargo", "build", "--release", "--offline", "--target-dir",
                    str(directory / "target")], cwd=directory, check=True)
    return directory / "target/release/crema-stem"


if __name__ == "__main__":
    print(build(Path(sys.argv[1]), Path(sys.argv[2])))
