"""Join the numerical source, original price definitions and motion ablations."""
import os
from pathlib import Path
from av_data import dump, digest
from verify_spoken import read, require, sources


def pack(root):
    base=root/"tree_public.py"
    old=read("tree-source.json")
    sources(old)
    require(digest(base)==old["program"])
    initial=base.read_text().split("\nif __name__ == ")[0]
    body=Path("motion_bits.py").read_text()
    part=body[body.index("BATCH_FITS="):]
    dst=root/"motion_public.py"
    with dst.open("x") as f:
        f.write(initial+"\n\n"+part)
    require(dst.stat().st_size<=256*1024)
    compile(dst.read_bytes(),"motion.py","exec")
    names=("motion_pack.py","motion_bits.py","MOTION_BITS.md","tree-source.json","tree_risk.py",
           "pooled.py","pooled_data.py")
    return dict(array=old["array"],program=digest(dst),bytes=dst.stat().st_size,samples=old["samples"],
                sources={k:digest(k) for k in names})


if __name__=="__main__":
    os.umask(0o077)
    print(dump(Path("motion-source.json"),pack(Path(os.environ["GRID_ROOT"]))))
