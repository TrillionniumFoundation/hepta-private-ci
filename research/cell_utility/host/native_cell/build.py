"""Link this study only, reusing a pinned, prebuilt native release dependency directory."""
from pathlib import Path
import subprocess
import sys


def build(deps, target):
    deps = Path(deps).resolve()
    flags = ["rustc", "--edition=2024", "-Dwarnings", "-Copt-level=2", "-Cstrip=symbols",
             "-L", "dependency="+str(deps)]
    for name in ("codex_hepta_neuron", "codex_hepta_types", "serde", "serde_json"):
        [lib] = deps.glob(f"lib{name}-*.rlib")
        flags.extend(["--extern", f"{name}={lib}"])
    source = Path(__file__).with_name("native.rs")
    subprocess.run(["rustfmt", "--edition", "2021", "--config", "imports_granularity=Item,skip_children=true", "--check", source], check=True)
    subprocess.run([*flags, source, "-o", target], check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
