"""Assemble the portable image training job with the tested native operator."""

from pathlib import Path
import sys
from adjoint_suite import source


def build_mnist():
    common = source().split("def write_rbf(")[0].rsplit("@torch.no_grad()", 1)[0]
    task = Path(__file__).with_name("mnist_trial.py").read_text()
    full = common + task.split("# LOCAL")[0] + task.split("# DRIVER")[1]
    compile(full, "mnist.py", "exec")
    return full


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_mnist())
