"""Fit only successful source-task actions. Prove the rounded ridge heads using integer residuals."""
from pathlib import Path
import sys

import numpy as np

from batch_view import DOMAINS,TOOLS,PINS,controls,panel
from room_data import check,digest,encode
from site_data import HERE,read,write

PLAN="75005e1bc5e678b38bcec64ed4f114fad92ea22d"
Q=1<<20
R=1<<96
COPY=(-1,)


def ridge(x,y):
    check(len(x)==len(y) and np.max(x)==1 and np.min(x)==0 and
          np.all(y.sum(axis=1)==1) and len(x)<65536,"exact counts")
    g=x.T@x+4*np.eye(x.shape[1],dtype=np.int64)
    b=x.T@y
    # z tracks the solution in units 2^-96. Exact evaluation of the residual
    # controls the distance to the continuous minimizer (lambda_min >= 4).
    a=g.astype(object)
    t=b.astype(object)*R
    z=np.zeros(t.shape,dtype=object)
    step=R//Q
    for _ in range(4):
        e=t-a@z
        delta=np.linalg.solve(np.asarray(g,dtype=float),np.asarray(e,dtype=float))
        z=z+np.vectorize(lambda f:int(round(f)),otypes=[object])(delta)
        residual=t-a@z
        norm2=(residual**2).sum(axis=0)
        w=(z+step//2)//step
        margin=(step-2*abs(z-w*step)).min(axis=0)
        if min(margin)>0 and np.all(norm2<4*margin**2):
            check(max(abs(w).sum(axis=0))<1<<60,"int64 prediction")
            return np.asarray(w,dtype="<i8")
    raise ArithmeticError("Q20 rounding not established")


def model(d,rows):
    all_labels=[r.y for r in rows]
    catalog=[()]+[(i,) for i in range(1,len(TOOLS[d]))]+sorted({v for v in all_labels if len(v)>1})
    x=np.array([r.x for r in rows],dtype=np.int64)
    paths={}
    meta={}
    for key,width in (("plain",129),("shape",158),("copy",158)):
        names=catalog+[COPY] if key=="copy" else catalog
        labels=[COPY if key=="copy" and 2<=r.n<=12 and r.y==(5+d,)*r.n else r.y for r in rows]
        y=np.eye(len(names),dtype=np.int64)[[names.index(label) for label in labels]]
        w=ridge(x[:,:width],y)
        paths[key]=(names,w)
        meta[key]=dict(shape=list(w.shape),weights=digest(w.tobytes()),copy_labels=labels.count(COPY),
                       order=digest(encode(names)),checked_roundings=int(w.size))
    return paths,meta


def fit(root):
    controls()
    manifest=dict(plan=PLAN,pins=PINS,domains={},kernel=read(HERE/"batch_build.json")["modules"],
                  fit=digest((HERE/"batch_fit.py").read_bytes()),view=digest((HERE/"batch_view.py").read_bytes()))
    trained={}
    for d,name in enumerate(DOMAINS):
        rows,record=panel(root,d,True)
        models,summary=model(d,rows)
        trained[name]=models
        manifest["domains"][name]=dict(training=record,models=summary)
    return trained,manifest


if __name__=="__main__":
    sys.stdout.buffer.write(encode(fit(Path(sys.argv[1]))[1]))
