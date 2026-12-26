"""Pack only the transparent initial-state experiment. No recordings or prelearned weights."""

import argparse
import ast
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def source():
    pieces = []
    for name in (
        "../qvi_torch.py",
        "boundary.py",
        "trajectory.py",
        "verify_initial.py",
    ):
        text = (HERE / name).read_text()
        lines = text.splitlines(True)
        for node in ast.parse(text).body:
            if isinstance(node, ast.ImportFrom) and node.module in (
                "qvi_torch",
                "boundary",
                "trajectory",
            ):
                for i in range(node.lineno - 1, node.end_lineno):
                    lines[i] = ""
        pieces.append("".join(lines))
    text = "\n\n".join(pieces)
    compile(text, "initial24.py", "exec")
    return text.encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    buf = source()
    with cli.parse_args().out.open("xb") as f:
        f.write(buf)
    print(len(buf), hashlib.sha256(buf).hexdigest())
