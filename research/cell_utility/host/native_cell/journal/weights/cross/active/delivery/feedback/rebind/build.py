"""Link the same release libraries, keeping the original native receipt checks."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def source():
    folder = Path(__file__).resolve().parent
    text = (folder.parents[2]/"active.rs").read_text()
    helpers = (text[:text.index("#[derive(Deserialize)]")]
               + text[text.index("fn input_for("):text.index("fn edit(")]
               + text[text.index("fn predict("):text.index("fn main()")])
    original = "assert_eq!(a.hidden_width(), 3);"
    if helpers.count(original) != 1:
        raise ValueError("unexpected native research helpers")
    return helpers.replace(original, "assert_eq!(a.hidden_width(), 60);") + (
        folder/"binding.rs").read_text()


def build(deps, target):
    if Path(target).exists():
        raise ValueError("new target required")
    libs = Path(deps).resolve()
    with TemporaryDirectory() as temp:
        code = Path(temp)/"binding.rs"
        code.write_text(source())
        subprocess.run(["rustfmt", "--edition", "2024", code], check=True)
        flags = ["rustc", "--edition=2024", "-Dwarnings", "-Copt-level=2", "-Cstrip=symbols",
                 "-L", "dependency="+str(libs)]
        for name in ("codex_hepta_neuron", "codex_hepta_types", "serde", "serde_json"):
            [lib] = libs.glob(f"lib{name}-*.rlib")
            flags.extend(["--extern", f"{name}={lib}"])
        subprocess.run([*flags, code, "-o", target], check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
