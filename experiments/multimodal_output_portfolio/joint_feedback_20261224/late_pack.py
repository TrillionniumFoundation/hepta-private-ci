"""Append a single-pass readout experiment to the numerical data and common evaluator."""
import os
from pathlib import Path

from av_data import dump, digest
from verify_spoken import read, require, sources


def pack(root):
    src = read("demand-source.json")
    sources(src)
    old = root/"demand_public.py"
    require(digest(old) == src["program"])
    initial = old.read_text().split("\ndef study71(")[0]
    part = Path("late.py").read_text()
    text = initial+"\n\n"+part[part.index("LATE_FITS ="):]
    require(len(text.encode()) <= 256*1024 and text.count("if __name__") == 1)
    compile(text, "late.py", "exec")
    dst = root/"late_public.py"
    with dst.open("x") as f:
        f.write(text)
    names = ("late_pack.py", "late.py", "LATE.md", "demand-source.json", "demand.py",
             "tree_risk.py", "pooled.py", "motion_bits.py", "OPTIONAL_CLOCK.md")
    return dict(array=src["array"], program=digest(dst), bytes=dst.stat().st_size,
                training=src["training"], sources={k:digest(k) for k in names})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("late-source.json"), pack(Path(os.environ["GRID_ROOT"])))
