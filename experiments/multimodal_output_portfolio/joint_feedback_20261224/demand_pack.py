"""Join the anonymous training source with the paid observation objective."""
import os
from pathlib import Path
from av_data import dump,digest
from verify_spoken import require,read,sources


def pack(root):
    p=root/"motion_public.py"
    prev=read("motion-source.json")
    sources(prev)
    require(digest(p)==prev["program"])
    base=p.read_text().split("\ndef study69(")[0]
    part=Path("demand.py").read_text()
    out=root/"demand_public.py"
    with out.open("x") as stream:
        stream.write(base+"\n\n"+part[part.index("DEMAND_FITS="):])
    compile(out.read_bytes(),"demand.py","exec")
    require(out.stat().st_size<=256*1024)
    files=("demand_pack.py","DEMAND.md","demand.py","motion-source.json","motion_bits.py","tree_risk.py",
           "pooled.py","OPTIONAL_CLOCK.md")
    return dict(program=digest(out),bytes=out.stat().st_size,array=prev["array"],
                training=7680,sources={k:digest(k)for k in files})


if __name__=="__main__":
    os.umask(0o077)
    dump(Path("demand-source.json"),pack(Path(os.environ["GRID_ROOT"])))
