"""Separate reduction error, nonlinearity, finite-horizon bounds and CPU measurements."""
import argparse
import json
import math
import sys
import time
from pathlib import Path
import numpy as np

from realization import HERE, HORIZON, ORDERS, PRIMARY, PINS, load, digest, check
from reduced import read, infer, bound, inputs, stable, convolution
from stem import HEADS
from program import reference


TOL = .01
NAMES = ("zero","pulse","unequal","left","right","sum","small","held","opposite","worst_linear")


def witness(v,pred,y):
    hits = np.argwhere(v.transpose(1,0,2)>TOL)
    if not len(hits):
        return None
    t,n,j = map(int,hits[0])
    return dict(tick=t,case=NAMES[n],head=HEADS[j//4],channel=j%4,
                absolute=float(v[n,t,j]),candidate=float(pred[n,t,j]),physical=float(y[n,t,j]))


def metrics(pred,y):
    e = abs(pred-y)
    check(e.shape==(10,HORIZON,28) and np.isfinite(e).all(),"score")
    return dict(peak=float(e.max()),rmse=float(np.sqrt((e**2).mean())),
                by_head=e.reshape(10,HORIZON,7,4).max(axis=(0,1,3)).tolist(),
                by_case=e.max(axis=(1,2)).tolist(),last32=float(e[:,64:].max()),
                failed_cases=int((e.max(axis=(1,2))>TOL).sum()),
                failed_cells=int((e>TOL).sum()),earliest=witness(e,pred,y),
                pulse_holds=[float(e[1,i].max()) for i in (0,1,4,12,24,48,72,95)],
                persistent_peaks=e[7:9].reshape(2,HORIZON,7,4).max(axis=(0,1,3)).tolist())


def nonlinear(y):
    result = []
    for name,defect in (("even",y[7]+y[8]-2*y[0]),("addition",y[5]-y[3]-y[4]+y[0])):
        d = abs(defect)
        i,j = map(int,np.unravel_index(d.argmax(),d.shape))
        above = np.argwhere(d>4*TOL)
        result.append(dict(test=name,peak=float(d[i,j]),minimum_affine_error=float(d[i,j]/4),
                           tick=i,head=HEADS[j//4],channel=j%4,
                           first_impossible_tick=int(above[0,0]) if len(above) else None))
    return result


def time_call(f,n=7):
    values = []
    f()
    for _ in range(n):
        t = time.process_time()
        f()
        values.append(time.process_time()-t)
    return dict(median=float(np.median(values)),min=min(values),max=max(values),calls=n)


def evaluate(folder):
    weights = json.loads((HERE/"WEIGHTS.json").read_bytes())
    physical = json.loads((HERE/"SYNTHETIC.json").read_bytes())["records"]
    records = []
    elapsed = {}
    for size,src,cap in zip(PINS,weights,physical,strict=True):
        check(size==src["size"]==cap["name"],"order")
        m = load(size)
        G,s,planes = read(folder,src)
        y0 = np.load(folder/(size+"-synthetic.npy"),allow_pickle=False)
        _,adversary,_ = bound(G,planes[PRIMARY])
        x = inputs(m,adversary)
        check(digest(x)==cap["inputs"] and digest(y0)==cap["outputs"],"capture identity")
        y = y0.reshape(len(x),HORIZON,-1).astype("d")
        full = convolution(G,x,planes[PRIMARY]["bias"])
        direct = reference(x).reshape(y.shape)
        instant = x @ G[0].T+planes[PRIMARY]["bias"]
        scratch = {}
        timing = {}
        for r,w in planes.items():
            row,u,b = bound(G,w)
            yy,state = infer(w,x)
            left,cursor = infer(w,x[:,:37])
            right,z = infer(w,x[:,37:],cursor)
            check(np.array_equal(np.concatenate((left,right),1),yy) and
                  np.array_equal(z,state),"chunked state")
            own = u[None]
            test = (infer(w,own)[0]-convolution(G,own,w["bias"]))[0,-1,row]
            gap = float(abs(test-b["peak"]))
            check(gap<1.e-10 and abs(yy-full).max()<=b["peak"]+1.e-10,"induced bound")
            passivity = stable(w["A"])
            check(passivity["certified"],"power certificate")
            scratch[r] = dict(rank=r,numerical_radius=float(abs(np.linalg.eigvals(w["A"])).max()),
                stability=passivity,linear_bound=b,witness_roundoff=gap,
                observed_linear_peak=float(abs(yy-full).max()),
                hankel_tail_relative=float(np.linalg.norm(s[r:])/np.linalg.norm(s)),
                physical=metrics(yy,y),bytes=sum(a.nbytes for a in w.values()),
                response_resume_bitwise=True)
            timing[r] = time_call(lambda:infer(w,x))
        timing["reference"] = time_call(lambda:reference(x))
        timing["instant"] = time_call(lambda:x@G[0].T+planes[PRIMARY]["bias"])
        timing["convolution"] = time_call(lambda:convolution(G,x,planes[PRIMARY]["bias"]))
        elapsed[size] = timing
        models = dict(size=size,state_count=2*m.d*m.layers,stored_source=(m.head.nbytes+m.book.nbytes),
                      controls=dict(direct=metrics(direct,y),static=metrics(instant,y),
                                    linearized=metrics(full,y)),
                      nonlinear=nonlinear(y),realizations=scratch,
                      initial_drive_aligned=float(x[7,0]@(m.matrix(0,0)[0].astype("d")@m.input.astype("d"))))
        records.append(models)
        print(size,scratch[PRIMARY]["physical"]["peak"],models["nonlinear"],file=sys.stderr,flush=True)
    (folder/"eval_times.json").write_text(json.dumps(elapsed,indent=2))
    return dict(cases=NAMES,heads=HEADS,horizon=HORIZON,orders=ORDERS,primary=PRIMARY,
                threshold=TOL,records=records)


if __name__=="__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder",type=Path)
    print(json.dumps(evaluate(a.parse_args().folder),indent=2,sort_keys=True,allow_nan=False))
