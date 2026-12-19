"""Run the Rust desktop preview from a verified resource-complete staged workspace."""
import argparse
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

@contextmanager
def staged_workspace(source, prepare):
    """Own only this invocation's resources until its child process exits."""
    parent = source / "target"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="desktop-font-workspace-", dir=parent) as temporary:
        # Keep repository-relative compile-time includes inside this invocation.
        staged = Path(temporary) / "apps/hepta-control-ui/rust"
        staged.mkdir(parents=True)
        for name in ("core", "web", "robrix-ui"):
            shutil.copytree(source / name, staged / name)
        manifest = (source / "Cargo.toml").read_text()
        patch_section = False
        lines = []
        for line in manifest.splitlines(keepends=True):
            header = line.strip()
            if header.startswith("["):
                patch_section = header == "[patch.crates-io]"
            if patch_section and not header.startswith("#"):
                line = re.sub(
                    r'\bpath\s*=\s*"([^"\\]+)"',
                    lambda match: "path = " + json.dumps(str((source / match[1]).resolve(strict=True))),
                    line,
                )
            lines.append(line)
        (staged / "Cargo.toml").write_text("".join(lines))
        shutil.copyfile(source / "Cargo.lock", staged / "Cargo.lock")
        shared = source.parent.parent / "hepta-ui-shared"
        if shared.is_dir():
            destination = Path(temporary) / "apps/hepta-ui-shared"
            destination.mkdir()
            for name in ("chat.rs", "chat_transport.rs"):
                shutil.copyfile(shared / name, destination / name)
        native = source.parent.parent / "hepta-native/resources"
        if native.is_dir():
            destination = Path(temporary) / "apps/hepta-native/resources"
            destination.mkdir(parents=True)
            for name in ("NATIVE-ASSETS.json", "NATIVE-DEPENDENCIES.json", "NATIVE-SDK-PATCH.json"):
                if (native / name).is_file():
                    shutil.copyfile(native / name, destination / name)
        prepare(offline=True, install=staged / "robrix-ui/resources/fonts")
        yield staged


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args, remaining = parser.parse_known_args()
    spec = importlib.util.spec_from_file_location("hepta_fonts", ROOT / "tools/prepare-fonts.py")
    fonts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fonts)
    fonts.prepare(offline=args.offline)
    source = ROOT / "rust"
    env = dict(os.environ)
    env["CARGO_TARGET_DIR"] = str(source / "target/desktop-build")
    # subprocess.run waits for (and on interruption terminates) its child before
    # the context removes this invocation's files. Other previews are untouched.
    with staged_workspace(source, fonts.prepare) as staged:
        subprocess.run(["cargo", "+1.96.0", "run", "--locked", "--manifest-path", str(staged / "Cargo.toml"),
                        "-p", "hepta-robrix-ui", "--bin", "hepta-robrix", *(["--offline"] if args.offline else []), *remaining],
                       env=env, check=True)
