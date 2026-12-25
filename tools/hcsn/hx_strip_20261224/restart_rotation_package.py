"""The compiled pair scan has the same arithmetic as the ordinary single-row device operator."""

from pathlib import Path
import sys
from restart_probe_package import build as probe
from restart_package import cpp


def build():
    root = Path(__file__).resolve().parent
    source = probe().split("def compare(unit,", 1)[0]
    old = cpp()
    marker = "    if (op == 3) {"
    assert old.count(marker) == 1 and source.count(repr(old)) == 1
    extra = "    " + (root / "restart_rotation.inc").read_text()
    assert extra.startswith("    if") and extra.endswith("\n")
    source = source.replace(repr(old), repr(old.replace(marker, extra + marker)))
    assert source.count("if op not in range(4):") == 1
    source = source.replace(
        "if op not in range(4):", "if op not in range(6) or (op in (4, 5) and x.size(0) % 2):"
    )
    source += (root / "restart_rotation.py").read_text()
    compile(source, "rotation_job.py", "exec")
    return source


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
