"""Append a character experiment and a fused LIF comparison to the tested price kernel."""

from pathlib import Path
import sys
from restart_package import build as device, cpp


def build():
    here = Path(__file__).resolve().parent
    src = device().split("def basis(x):", 1)[0]
    old = cpp()
    insert = (here / "restart_lif.inc").read_text()
    marker = "    if (op == 3) {"
    assert old.count(marker) == 1 and src.count(repr(old)) == 1
    new = old.replace(marker, insert + marker)
    src = src.replace(repr(old), repr(new)) + (here / "restart_char.py").read_text()
    compile(src, "char_job.py", "exec")
    return src


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
