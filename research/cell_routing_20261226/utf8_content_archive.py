"""Split and reconstruct the unedited trial log without dropping any condition."""
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import sys
from massive_panel import LANG,body,require

ROOT=Path(__file__).resolve().parent
PIN="87db9b320c0052f96426f7ebaed08d14b5a6ba150cc1ef88892e4f1fdc664864"
SCALE=("22","44","89","178")
NAMES=("first","sixth","eighth","clinc")


def partition(raw):
    require(sha256(raw).hexdigest()==PIN,"archive")
    doc=json.loads(raw)
    require(body(doc)+b"\n"==raw,"canonical")
    sizes=doc.pop("sizes")
    require(set(sizes)==set(SCALE),"scale set")
    return {"utf8_content_results.json":doc,**{"utf8_content_"+s+".json":sizes[s] for s in SCALE}}


def check():
    def read(f):
        data=(ROOT/f).read_bytes()
        value=json.loads(data)
        require(body(value)+b"\n"==data,"slice")
        return value
    result=read("utf8_content_results.json")
    sizes={s:read("utf8_content_"+s+".json") for s in SCALE}
    result["sizes"]=sizes
    data=body(result)+b"\n"
    partition(data)
    calls=8*len(SCALE)+result["generation"]["calls"]
    for s in SCALE:
        panels=sizes[s]["panels"]
        require(set(panels)==set(NAMES),"panels")
        for name,count in zip(NAMES,(2320,2900,1600,4500),strict=True):
            x=panels[name]
            calls+=x["calls"]
            require(x["overall"]["strings"]==count,"strings")
            if name=="clinc":
                continue
            for group,langs in (("overall",LANG),("seen",LANG[:4]),("transfer",LANG[4:])):
                rows=[x["languages"][j] for j in langs]
                for mode in ("joint","content"):
                    totals=[r["bytes"]+(r["strings"] if mode=="joint" else 0) for r in rows]
                    for kind in ("global","local","uniform","native"):
                        loss=fsum(r[mode][kind]["bits_per_event"]*n for r,n in zip(rows,totals,strict=True))
                        require(abs(loss/sum(totals)-x[group][mode][kind]["bits_per_event"])<=1.e-12,
                                "weighted language sum")
                        for column in ("native_wins","native_losses"):
                            require(sum(r[mode][kind][column] for r in rows)==x[group][mode][kind][column],
                                    "paired counts")
    require(calls==result["calls"]==660,"call accounting")
    return data


if __name__=="__main__":
    if len(sys.argv)>1:
        for name,row in partition(Path(sys.argv[1]).read_bytes()).items():
            with (ROOT/name).open("xb") as out:
                out.write(body(row)+b"\n")
    sys.stdout.buffer.write(check())
