"""Use the exact image split and the same fused boundary implementation."""

from pathlib import Path
import sys
from mnist_package import build_mnist


def build_patch():
    main = build_mnist().split("class PairedAttention")[0]
    script = Path(__file__).with_name("patch_trial.py").read_text()
    code = main + script.split("# LOCAL")[0] + script.split("# PATCH")[1]
    compile(code, "patch.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_patch())
