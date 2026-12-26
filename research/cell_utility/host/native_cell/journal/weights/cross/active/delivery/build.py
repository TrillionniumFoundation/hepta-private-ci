"""Compile the existing research loader with the width and frame limits for sums."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def source_text():
    source = Path(__file__).resolve().parents[1]/"active.rs"
    raw = source.read_text()
    changes = (("assert_eq!(a.hidden_width(), 3);", "assert!((1..=60).contains(&a.hidden_width()));"),
               ("assert!(line.len() <= 4096);", "assert!(line.len() <= 8192);"))
    for original, updated in changes:
        if raw.count(original) != 1:
            raise ValueError("unexpected loader")
        raw = raw.replace(original, updated)
    return raw


def build(deps, target):
    deps = Path(deps).resolve()
    if Path(target).exists():
        raise ValueError("choose a new local executable path")
    with TemporaryDirectory() as temp:
        src = Path(temp)/"delivery.rs"
        src.write_text(source_text())
        subprocess.run(["rustfmt", "--edition", "2024", "--check", src], check=True)
        flags = ["rustc", "--edition=2024", "-Dwarnings", "-Copt-level=2", "-Cstrip=symbols",
                 "-L", "dependency="+str(deps)]
        for name in ("codex_hepta_neuron", "codex_hepta_types", "serde", "serde_json"):
            [lib] = deps.glob(f"lib{name}-*.rlib")
            flags.extend(["--extern", f"{name}={lib}"])
        subprocess.run([*flags, src, "-o", target], check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
