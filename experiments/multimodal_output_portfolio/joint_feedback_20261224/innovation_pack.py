"""Bind the same anonymous numbers and original modules to the new forecast innovation."""
import os
from pathlib import Path
from av_data import digest,dump
from verify_spoken import read,require,sources


def pack(folder):
    src=read("origin-source.json")
    sources(src)
    old=folder/"origin_public.py"
    require(digest(old)==src["program"])
    base=old.read_text().split("\ndef study77(")[0]
    extra=Path("innovations.py").read_text()
    text=base+"\n\n"+extra[extra.index("STREAM_FITS="):]
    require(len(text.encode())<=256*1024 and text.count("if __name__")==1)
    compile(text,"innovations.py","exec")
    out=folder/"stream_public.py"
    with out.open("x") as f:
        f.write(text)
    files=("INNOVATION.md","innovation_pack.py","innovations.py","origin-source.json","origin_encoder.py",
           "pooled.py","tree_risk.py","motion_bits.py","late.py","demand.py")
    return dict(program=digest(out),bytes=out.stat().st_size,array=src["array"],
                training=src["training"],sources={k:digest(k)for k in files})


if __name__=="__main__":
    os.umask(0o077)
    dump(Path("stream-source.json"),pack(Path(os.environ["GRID_ROOT"])))
