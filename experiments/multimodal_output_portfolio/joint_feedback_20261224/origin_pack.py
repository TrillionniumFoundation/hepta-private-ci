"""Append the initial encoder trial to the numerical data and common evaluator."""
import os
from pathlib import Path

from av_data import dump, digest
from verify_spoken import read, require, sources


def pack(root):
    src = read("late-source.json")
    sources(src)
    old = root/"late_public.py"
    require(digest(old) == src["program"])
    initial = old.read_text().split("\ndef study72(")[0]
    part = Path("origin_encoder.py").read_text()
    text = initial+"\n\n"+part[part.index("ORIGIN_FITS ="):]
    require(len(text.encode()) <= 256*1024 and text.count("if __name__") == 1)
    compile(text, "origin_encoder.py", "exec")
    dst = root/"origin_public.py"
    with dst.open("x") as f:
        f.write(text)
    names = ("origin_pack.py", "origin_encoder.py", "ORIGIN.md","late.py", "late-source.json", "demand.py",
             "tree_risk.py", "pooled.py", "motion_bits.py", "OPTIONAL_CLOCK.md")
    return dict(array=src["array"], program=digest(dst), bytes=dst.stat().st_size,
                training=src["training"], sources={k:digest(k) for k in names})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("origin-source.json"), pack(Path(os.environ["GRID_ROOT"])))
