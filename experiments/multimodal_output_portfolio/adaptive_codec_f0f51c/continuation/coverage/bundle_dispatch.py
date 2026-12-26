"""Assemble exactly the tested public Python files for the standalone device run."""

import ast
import sys
from pathlib import Path


def bundle():
    here = Path(__file__).resolve().parent
    base = (here / "soft_dispatch.py").read_text()
    bench = (here / "device_dispatch.py").read_text()
    lines = bench.splitlines(keepends=True)
    (target,) = [
        n
        for n in ast.parse(bench).body
        if isinstance(n, ast.ImportFrom) and n.module == "soft_dispatch"
    ]
    script = (
        base + "\n" + "".join(lines[: target.lineno - 1] + lines[target.end_lineno :])
    )
    compile(script, "dispatch.py", "exec")
    return script.encode()


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as f:
        f.write(bundle())
