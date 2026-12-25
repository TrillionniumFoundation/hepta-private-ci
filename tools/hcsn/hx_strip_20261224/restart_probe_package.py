"""Assemble a fresh readout experiment with the existing generator and no teacher side channels."""

import sys
from pathlib import Path
from restart_solve_package import build as solve


def build():
    code = solve()
    head = code.split("def schur(mat,", 1)[0]
    data = code[code.index("def data(unit,") : code.index("def setup_matrix(x):")]
    create = code[code.index("def create(smoke=False)") : code.index("def suite_solve():")]
    code = head + data + create + Path(__file__).with_name("restart_probe.py").read_text()
    compile(code, "probe_job.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
