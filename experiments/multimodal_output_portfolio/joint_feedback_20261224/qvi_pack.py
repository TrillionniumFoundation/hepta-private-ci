"""Produce a training-only source. Remove all 3072 development columns before staging."""
import os
from pathlib import Path
import base64
import hashlib
import lzma
import runpy
import numpy as np
from av_data import digest,dump
from verify_spoken import read,sources,require


def pack(folder):
    src=read("origin-source.json")
    sources(src)
    old=folder/"origin_public.py"
    require(digest(old)==src["program"])
    base=old.read_text().split("\ndef study77(")[0]
    packed=runpy.run_path(str(old))["PUBLIC_NUMBERS"]
    raw=lzma.decompress(base64.b64decode(packed,validate=True))
    require(hashlib.sha256(raw).hexdigest()==src["array"])
    train=np.frombuffer(raw,np.uint8).reshape(22,10752)[:,:7680].tobytes()
    array=hashlib.sha256(train).hexdigest()
    require(base.count(packed.decode())==1 and base.count(src["array"])==1)
    base=base.replace(packed.decode(),base64.b64encode(lzma.compress(train)).decode())
    base=base.replace(src["array"],array).replace("22, 10752","22, 7680").replace("[22,10752]","[22,7680]")
    body=Path("qvi_tensor.py").read_text()
    policy=Path("qvi_portfolio.py").read_text()
    source=base+"\n\n"+body+"\n"+policy[policy.index("QVI_FITS="):]
    require(len(source.encode())<=256*1024 and source.count("if __name__")==1)
    compile(source,"qvi_public.py","exec")
    out=folder/"qvi_public.py"
    with out.open("x")as f:
        f.write(source)
    files=("QVI_PORTFOLIO.md","qvi_pack.py","qvi_tensor.py","qvi_portfolio.py","origin-source.json",
           "origin_encoder.py","pooled.py","tree_risk.py","motion_bits.py","late.py","demand.py")
    return dict(program=digest(out),bytes=out.stat().st_size,array=array,training=7680,
                sources={k:digest(k)for k in files})


if __name__=="__main__":
    os.umask(0o077)
    dump(Path("qvi-source.json"),pack(Path(os.environ["GRID_ROOT"])))
