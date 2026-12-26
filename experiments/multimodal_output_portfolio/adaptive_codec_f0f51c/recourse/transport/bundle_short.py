"""Make a single-file CUDA benchmark. No recordings, logits, identifiers or model weights."""

import argparse
import ast
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def source():
    pieces = []
    for path in [
        HERE / "../../qvi_torch.py",
        HERE / "short.py",
        HERE / "transport_checks.py",
    ]:
        text = path.read_text()
        lines = text.splitlines(True)
        for node in ast.parse(text).body:
            if isinstance(node, ast.ImportFrom) and node.module in (
                "qvi_torch",
                "short",
            ):
                for i in range(node.lineno - 1, node.end_lineno):
                    lines[i] = ""
        pieces.append("".join(lines))
    text = "\n\n".join(pieces)
    compile(text, "moment12.py", "exec")
    return text.encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    p = cli.parse_args().out
    buf = source()
    with p.open("xb") as dst:
        dst.write(buf)
    print(len(buf), hashlib.sha256(buf).hexdigest())
