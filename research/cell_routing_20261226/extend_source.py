"""Deduplicated official CLINC150/OOS test split for a separate dispatch replay."""
from pathlib import Path
import sys
import numpy as np

from clinc_panel import DATA,REV,extract
from massive_data import checked
from massive_encoder import VERSION,load
from massive_panel import body,digest,require
from massive_second import encode
from reserve_source import unique
from wide_source import pin


def panel(folder):
    meta,_,_=extract(folder)
    raw=checked(folder/"data_full.json",DATA)
    history=[s for k in ("train","oos_train","val","oos_val") for s,c in raw[k]]
    records=raw["test"]+raw["oos_test"]
    require(len(raw["test"])==4500 and len(raw["oos_test"])==1000,"split")
    words=[s for s,c in records]
    keep=unique(history,words)
    labels=[meta["actions"].index(c) if c!="oos" else -1 for s,c in records]
    y=np.array(labels,dtype=np.int64)[keep]
    text=[s for s,ok in zip(words,keep,strict=True) if ok]
    return text,y,dict(data=DATA,revision=REV,encoder=VERSION,keep=digest(keep.tolist()),
                       labels=digest(y.tolist()),words=digest(text),history=digest(history),
                       known=int((y>=0).sum()),unknown=int((y<0).sum()))


def generate(folder,model,output):
    text,y,meta=panel(folder)
    network,tok,versions=load(model)
    z,profile=encode(text,tok,network)
    require(z.shape==(len(y),384) and np.isfinite(z).all(),"features")
    meta.update(vectors=pin(z),pieces=profile[2],versions=versions)
    with output.open("xb") as f:
        np.savez(f,z=z,y=y)
    return meta


def read(path,record):
    with np.load(path,allow_pickle=False) as f:
        y,z=f["y"],f["z"]
    require(z.shape==(len(y),384) and z.dtype==np.float64 and y.dtype==np.int64 and
            np.isfinite(z).all() and pin(z)==record["vectors"] and
            digest(y.tolist())==record["labels"] and
            record["data"]==DATA and record["revision"]==REV and record["encoder"]==VERSION and
            int((y>=0).sum())==record["known"] and int((y<0).sum())==record["unknown"],"panel")
    return z,y


if __name__=="__main__":
    sys.stdout.buffer.write(body(generate(*map(Path,sys.argv[1:])))+b"\n")
