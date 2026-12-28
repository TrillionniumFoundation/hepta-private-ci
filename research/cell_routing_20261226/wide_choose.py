"""Choose on A and B development rows only. C has no local development search."""
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np
from feedback_trial import sequence,tasks
from massive_data import checked
from massive_panel import body,digest,require
from wide_edit import choose,unit
from wide_source import pin

SOURCE="89088c39f880359865ec732ac2993edf8d8e1196e7d25c4f32b23ea8a3c7c212"
FEEDBACK="4820087d74d215822a0a89f82871af2b08c99723550d0fc91b83bc6f03f73b92"


def cases(folder,old):
    manifest=checked(folder/"wide_source.json",SOURCE)["tasks"]
    choices=checked(old,FEEDBACK)["choices"]
    controls={t.name.lower():t for t in tasks()}
    for key in ("a","b","c"):
        meta=manifest[key]
        with np.load(folder/(key+".npz"),allow_pickle=False) as f:
            require(set(f.files)==set(meta),"inventory")
            values={k:f[k] for k in f.files}
        for k,v in values.items():
            if k=="y":
                require(digest(v.tolist())==meta["y"]["labels"],"ten-shot input")
            else:
                require(v.shape==(meta[k]["count"],384) and pin(v)==meta[k]["values"],"features")
        origin=values["x"].mean(axis=0)
        x=unit(values["x"]-origin)
        p=unit(values["terms"]-origin)
        if key=="c":
            y=values["y"]
            require(len(y)==770 and (np.bincount(y,minlength=77)==10).all(),"bank support")
            yield "C10",(x,y,p),None,None,origin
            continue
        t=controls[key]
        dev=unit(values["dev"]-origin)
        require(len(t.x)==len(x) and len(t.truth)==len(dev),"rows")
        for width in (0,3):
            case=t.name+str(width)
            y,m,d=sequence(t,width)
            require(d==choices[case]["feedback"],"same support")
            yield case,(x[m>0],y[m>0],p),dev,t.truth,origin


def transfer(left,right,which):
    pairs=[]
    for a,b in zip(left["grids"][which],right["grids"][which],strict=True):
        require(a["params"]==b["params"],"common grid")
        n,m=left["size"],right["size"]
        def rate(k):
            return F(a[k],n)+F(b[k],m)
        pairs.append((-rate("hits"),rate("lost"),rate("changes"),a["params"]))
    return min(pairs)[-1]


def freeze(folder,old):
    out={}
    for case,fit,x,y,_ in cases(folder,old):
        if case!="C10":
            out[case]=choose(*fit,x,y)
            print(case,out[case]["prior"],[(k,r["hits"],r["params"]) for k,r in
                  out[case]["best"].items()],file=sys.stderr,flush=True)
    c={k:transfer(out["A3"],out["B3"],k) for k in ("edit","bp")}
    return dict(source=SOURCE,previous=FEEDBACK,choices=out,C10=c)


if __name__=="__main__":
    sys.stdout.buffer.write(body(freeze(*map(Path,sys.argv[1:])))+b"\n")
