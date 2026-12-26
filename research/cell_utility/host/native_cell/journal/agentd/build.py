"""Compile the unedited agentd ownership module, not an entire daemon."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

BLOB = "58b196367826f87b9a0c65f7d24fd229b8d47413"


def build(deps, source, target):
    deps = Path(deps).resolve()
    source = Path(source).resolve(strict=True)
    actual = subprocess.check_output(["git", "hash-object", source], text=True).strip()
    if actual != BLOB:
        raise ValueError("unpinned agentd module")
    here = Path(__file__).with_name("probe.rs")
    subprocess.run(["rustfmt", "--edition", "2024", "--check", here], check=True)
    flags = ["rustc", "--edition=2024", "-Dwarnings", "-Copt-level=2", "-Cstrip=symbols",
             "-L", "dependency="+str(deps)]
    with TemporaryDirectory() as tmp:
        link = Path(tmp)/"libactual_owner.rlib"
        for name in ("codex_hepta_neuron", "codex_hepta_types", "codex_hepta_infer_core",
                     "serde", "serde_json"):
            [lib] = deps.glob(f"lib{name}-*.rlib")
            flags.extend(["--extern", f"{name}={lib}"])
            if name == "codex_hepta_neuron":
                subprocess.run([*flags, "--crate-type", "rlib", "--crate-name", "actual_owner",
                                source, "-o", link], check=True)
        subprocess.run([*flags, "--extern", "actual_owner="+str(link), here, "-o", target],
                       check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
