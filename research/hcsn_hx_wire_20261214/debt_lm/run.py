"""Compare only the loss operator at a fixed double-pasted contract."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cpu_lm"))
import train
from train import np, data, T, D, SEEDS, Kernel
from decode import Decoder, check
from replay import warm_bp
from fisher import fit, verify, initialize
from debt_put.solution import contract, pair, PANELS
from scipy.interpolate import CubicHermiteSpline

MODES = ("put","two_hits")
TAGS = ("wire","decode","warm","direct")


def channels(name):
    if name not in MODES:
        raise ValueError(name)
    h,q=contract(**PANELS["A"])
    def forces(x):
        return pair(h,q,x,panic=name=="two_hits")
    grid=np.arange(5121)/1024.
    c,p,dc,dp=forces(grid)
    curve=CubicHermiteSpline(grid,np.stack([c,p],1),np.stack([dc,dp],1),extrapolate=False)
    table=np.ascontiguousarray(np.column_stack([curve.c[:,:,0].T,curve.c[:,:,1].T]))
    c0,p0=map(float,forces(.32)[:2])
    mid=(grid[:-1]+grid[1:])*.5
    cc,pp,dcc,dpp=forces(mid)
    err=float(np.abs(curve(mid)-np.stack((cc,pp),axis=1)).max())
    diff=float(np.abs(curve(mid,1)-np.stack((dcc,dpp),axis=1)).max())
    if err>1.e-9 or diff>1.e-7:
        raise ValueError(("channel table",err,diff))
    meta=dict(alpha=h.alpha,m=h.m,B=h.B,C=h.C,q=q,rest=[c0,p0],
              mid_error=err,mid_deriv_error=diff)
    return (table,c0,p0),meta,forces


def wire_check(op,forces,raw):
    p=train.init(71)
    rows=raw[np.array([111,1444])[:,None]+np.arange(T+1)]
    x=p["e"][rows[:,:T]]
    w=p["w"]
    c0,p0=forces(.32)[:2]
    s=np.zeros((2,D))
    a=np.zeros_like(s)
    m=np.zeros_like(s)
    msg=np.empty_like(x)
    for i in range(T):
        v=np.tanh(x[:,i]+m@w)
        c,pay=forces(.32+s)[:2]
        r=.65*(pay-p0)
        s=.62*s+.171*v-.38*(.8*(c-c0)+r-a)
        a=.848*a+.152*r
        m=.35*m+2.6*s
        msg[:,i]=m
    wire,_,_=op.move("hx",x,w)
    _,_,grad=train.loss(op,"hx",p,rows,True)
    err={"closed_form":float(np.abs(wire-msg).max())}
    rng=np.random.default_rng(70)
    for k in p:
        direction=rng.normal(size=p[k].shape)
        direction/=np.linalg.norm(direction)
        def value(u):
            return train.loss(op,"hx",{**p,k:p[k]+u*direction},rows)[0].mean()
        delta=2e-5
        err[k]=float(abs((value(delta)-value(-delta))/(2*delta)-np.sum(grad[k]*direction)))
    if max(err.values())>2e-8:
        raise ValueError(("wire pullback",err))
    return err


def main(args):
    raw,valid,test,parts=train.read(args.corpus)
    rows=data.windows(raw)
    coefficients,meta,forces=channels(args.mode)
    wire,op=Kernel(coefficients),Decoder(coefficients)
    errors=dict(wire=wire_check(wire,forces,raw),decode=check(op,raw),
                direct=verify(op,initialize(rows),rows))
    print(args.mode,meta,errors,flush=True)
    if not args.out:
        return
    train.train(wire,"hx",3,raw,valid,test,True)
    train.train(op,"decode",3,raw,valid,test,True)
    obj=dict(mode=args.mode,hash=data.HASH,parts=parts,contract=meta,
             test_tokens=len(test)*T,checks=errors,rows=[])
    for i,seed in enumerate(SEEDS):
        offset=(2*i+MODES.index(args.mode))%4
        order=TAGS[offset:]+TAGS[:offset]
        row=dict(seed=seed,order=order)
        for method in order:
            if method=="wire":
                r=train.train(wire,"hx",seed,raw,valid,test)
                bpc=r["bpc"]
            elif method=="decode":
                r=train.train(op,"decode",seed,raw,valid,test)
                bpc=r["bpc"]
            elif method=="warm":
                r=warm_bp(op,raw,rows,valid,test,seed)
                bpc=r["best"]["test"]
            else:
                r=fit(op,rows,valid,test,parts,errors["direct"])
                bpc=r["test"]
            row[method]=r
            print(args.mode,seed,method,bpc,r["cpu_s"],flush=True)
        obj["rows"].append(row)
        tmp=args.out.with_suffix(".partial")
        tmp.write_text(json.dumps(obj,allow_nan=False,indent=2)+"\n")
        tmp.replace(args.out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("mode",choices=MODES)
    parser.add_argument("--out",type=Path)
    main(parser.parse_args())
