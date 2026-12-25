"""Build one self-contained, offline, anonymous training program from the public GRID features."""
from pathlib import Path
import os
from av_data import dump, digest
from verify_spoken import require, read


def pack(root):
    base = root/"pooled_public.py"
    ref = read("pooled-source.json")
    require(digest(base) == ref["program"])
    initial = base.read_text().split("\nif __name__ == ")[0]
    body = Path("tree_risk.py").read_text()
    part = body[body.index("NAMES = "):]
    dst = root/"tree_public.py"
    dst.write_text(initial+"\n\n"+part)
    require(dst.stat().st_size <= 256*1024)
    compile(dst.read_bytes(), "study.py", "exec")
    names = ("TREE_RISK.md", "tree_risk.py", "tree_pack.py", "pooled-source.json", "pooled.py", "pooled_data.py")
    return dict(array=ref["array"], program=digest(dst), bytes=dst.stat().st_size, samples=ref["samples"],
                sources={k: digest(k) for k in names})


if __name__ == "__main__":
    os.umask(0o077)
    print(dump(Path("tree-source.json"), pack(Path(os.environ["GRID_ROOT"]))))
