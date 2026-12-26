"""Build both research executables in a temporary project. Supply Hepta sources for HIA."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
RS = next(root / "codex-rs" for root in HERE.parents if (root / "codex-rs/hepta-types").is_dir())


def run():
    if len(sys.argv) > 2:
        raise SystemExit("python3 -B replay.py [path/to/Hepta]")
    with TemporaryDirectory() as build:
        folder = Path(build)
        source = RS / "hepta-ndu/src/bin/ndu-modality-portfolio.rs"
        (folder / "Cargo.toml").write_text(f'''[workspace]
[package]
name = "ndu-output-replay"
version = "0.0.0"
edition = "2024"
[dependencies]
codex-hepta-types = {{ path = {json.dumps(str(RS / "hepta-types"))} }}
codex-hepta-neuron = {{ path = {json.dumps(str(RS / "hepta-neuron"))} }}
[[bin]]
name = "critic"
path = {json.dumps(str(HERE / "critic.rs"))}
[[bin]]
name = "ndu-modality-portfolio"
path = {json.dumps(str(source))}
''')
        shutil.copyfile(RS / "Cargo.lock", folder / "Cargo.lock")
        subprocess.run(["cargo", "build", "--release", "--target-dir", str(folder)], cwd=folder, check=True)
        critic = folder / "release/critic"
        for payload in (b"", bytes(8*(1668 + 21*49152) + 1),
                        b"\xFF"*7+b"\x7F"+bytes(8*(1668 + 21*49152 - 1))):
            test = subprocess.run([critic], capture_output=True, input=payload, timeout=10)
            if test.returncode != 1 or test.stdout:
                raise SystemExit("invalid critic input was not rejected cleanly")
        subprocess.run([sys.executable, "-B", HERE / "check_critic.py", critic], check=True)
        if len(sys.argv) == 2:
            subprocess.run([sys.executable, "-B", HERE / "check_hia.py", sys.argv[1],
                            folder / "release/ndu-modality-portfolio"], check=True)


if __name__ == "__main__":
    run()
