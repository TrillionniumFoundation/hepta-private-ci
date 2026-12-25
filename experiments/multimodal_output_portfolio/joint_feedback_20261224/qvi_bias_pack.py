"""Use the identical training-only input and model before the bias correction."""
import os
from pathlib import Path
from av_data import digest,dump
from verify_spoken import read,sources,require


def pack(folder):
    src=read("qvi-source.json")
    sources(src)
    old=folder/"qvi_public.py"
    require(src["program"]==digest(old))
    base=old.read_text().split("\ndef study82(")[0]
    update=Path("qvi_bias.py").read_text()
    text=base+"\n\n"+update[update.index("BIAS_FITS="):]
    require(len(text.encode())<=256*1024 and text.count("if __name__")==1)
    compile(text,"bias_public.py","exec")
    out=folder/"bias_public.py"
    with out.open("x")as f:
        f.write(text)
    files=("QVI_BIAS.md","qvi_bias_pack.py","qvi_bias.py","qvi-source.json","qvi-training.json","qvi_portfolio.py")
    return dict(program=digest(out),bytes=out.stat().st_size,array=src["array"],training=src["training"],
                sources={k:digest(k) for k in files})


if __name__=="__main__":
    os.umask(0o077)
    dump(Path("bias-source.json"),pack(Path(os.environ["GRID_ROOT"])))
