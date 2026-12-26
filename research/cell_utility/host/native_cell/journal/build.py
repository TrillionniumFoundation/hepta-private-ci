"""Build the research worker against the same pinned native release libraries."""
from pathlib import Path
import subprocess
import sys


def build(deps, target):
    deps = Path(deps).resolve()
    source = Path(__file__).with_name("cell.rs")
    subprocess.run(["rustfmt", "--edition", "2024", "--check", source], check=True)
    flags = ["rustc", "--edition=2024", "-Dwarnings", "-Copt-level=2", "-Cstrip=symbols",
             "-L", "dependency="+str(deps)]
    for name in ("codex_hepta_neuron", "codex_hepta_types", "codex_hepta_infer_core",
                 "serde", "serde_json"):
        [lib] = deps.glob(f"lib{name}-*.rlib")
        flags.extend(["--extern", f"{name}={lib}"])
    subprocess.run([*flags, source, "-o", target], check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
