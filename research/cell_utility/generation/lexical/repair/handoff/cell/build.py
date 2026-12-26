"""Link one isolated study binary to the same prebuilt local release dependencies."""
from pathlib import Path
import subprocess
import sys


def build(deps, target):
    deps = Path(deps).resolve()
    source = Path(__file__).with_name("reader.rs")
    subprocess.run(["rustfmt", "--edition", "2021", "--config",
                    "imports_granularity=Item,skip_children=true", "--check", source], check=True)
    flags = ["rustc", "--edition=2024", "-Dwarnings", "-Copt-level=2", "-Cstrip=symbols",
             "-L", "dependency="+str(deps)]
    for name in ("codex_hepta_neuron", "codex_hepta_types"):
        matches = list(deps.glob(f"lib{name}-*.rlib"))
        if len(matches) > 1:
            repo = Path(__file__).resolve().parents[7]
            matches = [f for f in matches if str(repo/"codex-rs")+"/" in
                       (deps/(f.stem[3:]+".d")).read_text()]
        [lib] = matches
        flags.extend(["--extern", f"{name}={lib}"])
    subprocess.run([*flags, source, "-o", target], check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
