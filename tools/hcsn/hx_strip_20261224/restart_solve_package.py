"""Use the same CUDA path and the same teacher generator as the mean-only baseline."""

import sys
from pathlib import Path
from restart_device_package import build as device


def build():
    lead = device().split("def code(unit,", 1)[0]
    tail = Path(__file__).with_name("restart_solve.py").read_text()
    code = lead + tail
    compile(code, "solve_job.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
