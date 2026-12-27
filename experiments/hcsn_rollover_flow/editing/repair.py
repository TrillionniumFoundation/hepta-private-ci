"""Closed local updates on 90 native parameters, plus a low-cost trace readout."""
import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[v]="1"

from pathlib import Path
import json
import argparse
import numpy as np
from hashlib import sha256
from scipy.linalg import cho_solve, cho_factor
from scipy.spatial.distance import cdist
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits
from replay import load, locate, checked, replay, compare
from study import (SEED, RIDGE, timed, normalize, add_bias, HX, table, design, random_map)
from local import ridge, acc, cg


def pack(packet, native, train, new_weight):
    """Fold normalization and bias into an in-memory HCSNQ001 head without any write."""
    average=native[train].mean(0)
    sigma=np.maximum(1e-8,native[train].std(0))
    folded=new_weight[:-1]/(np.sqrt(8)*sigma[:,None])
    intercept=new_weight[-1]-average @ folded
    new=packet[:806] + np.concatenate((folded.ravel(),intercept)).astype('<f8').tobytes()
    if new[:806]!=packet[:806] or len(new)!=1526:
        raise ArithmeticError("changed native body or layout")
    return new


def score(native,packet):
    readout=np.frombuffer(packet,"<f8",90,806).reshape(9,10)
    return native @ readout[:-1]+readout[-1]


def closed(native,logits,y,ids,fold,packet):
    train=(ids!=fold)&(ids!=(fold+1)%5)
    guard=ids==(fold+1)%5
    test=ids==fold
    z=add_bias(normalize(native,train))
    t=np.eye(10)[y]
    mean=native[train].mean(0)
    sigma=np.maximum(1e-8,native[train].std(0))
    old=np.frombuffer(packet,"<f8",90,806).reshape(9,10)
    old_in_basis=np.vstack((old[:-1]*(np.sqrt(8)*sigma[:,None]),old[-1]+mean @ old[:-1]))
    # Observe the strongest current competitor per sample. Correct only violated margins.
    rows=np.arange(len(y))
    rival=np.argmax(np.where(t==1,-np.inf,logits),axis=1)
    gap=logits[rows,y]-logits[rows,rival]
    correction=.5*np.maximum(1.-gap,0.)[:,None]*(t-np.eye(10)[rival])
    out={}
    for method,initial,target in [('squared',np.zeros_like(old_in_basis),t),('margin',old_in_basis,correction)]:
        def proposal():
            return pack(packet,native,train,initial+ridge(z[train],target[train],RIDGE))
        candidate,ms=timed(proposal,9)
        predicted=score(native,candidate)
        ideal=z @ (initial+ridge(z[train],target[train],RIDGE))
        difference=float(np.abs(predicted-ideal).max())
        if not np.all(np.isfinite(predicted)) or difference>1.e-9:
            raise ArithmeticError("repacked head changed desired output")
        accepted=acc(predicted[guard],y[guard])>acc(logits[guard],y[guard])
        chosen=candidate if accepted else packet
        out[method]=dict(accepted=accepted, proposed=acc(predicted[test],y[test]),
                    after_gate=acc(score(native,chosen)[test],y[test]),max_error=difference,
                    candidate_sha256=sha256(candidate).hexdigest(), selected_sha256=sha256(chosen).hexdigest(),
                    solve_pack_ms=ms,guard=acc(predicted[guard],y[guard]))
    out.update(original=acc(logits[test],y[test]),original_guard=acc(logits[guard],y[guard]))
    return out


def secants(trail):
    # Equal 4-tick spacings entirely inside each 10-tick frame, no oracle states.
    f=trail.reshape(len(trail),8,10,4)
    level=f[:,:,9]
    speed=level-f[:,:,1]
    curvature=level-2*f[:,:,5]+f[:,:,1]
    return tuple(x.reshape(len(trail),32) for x in (level,speed,curvature))


def feature_eval(rows,y,ids,fold,lut):
    tr=ids!=fold
    ts=~tr
    target=np.eye(10)[y[tr]]
    raw=add_bias(normalize(rows,tr))
    standardized=normalize(rows,tr)
    _,a,p,r=random_map(standardized,SEED+fold,lut)
    hx=add_bias(normalize(np.column_stack((a,p)),tr))
    relu=add_bias(normalize(np.column_stack((np.maximum(0.,r),np.maximum(0.,-r))),tr))
    k=np.exp(-.5*cdist(raw[tr],raw[tr],"sqeuclidean"))
    np.fill_diagonal(k,1+RIDGE)
    w=cho_solve(cho_factor(k),target)
    result=dict(rbf=acc(np.exp(-.5*cdist(raw[ts],raw[tr],"sqeuclidean")) @ w,y[ts]))
    for name,z in [('linear',raw),('hx256',hx),('relu256',relu)]:
        result[name]=acc(z[ts] @ ridge(z[tr],target,RIDGE),y[ts])
    return result


def scaling(traces,y,ids,lut):
    result=[]
    train=ids!=0
    test=~train
    t=np.eye(10)[y[train]]
    for width in (8,32,128,256,512,1024):
        z,design_ms=timed(lambda:design(traces,train,SEED,lut,width),3)
        h=z[train]
        exact,ms=timed(lambda:ridge(h,t,RIDGE),3)
        approximate,ms12=timed(lambda:cg(h,t,RIDGE,12),3)
        result.append(dict(dual_features=width*2,all_design_ms=design_ms,
                 solve_ms=ms,acc=acc(z[test]@exact,y[test]),cg12_ms=ms12,
                 cg12_acc=acc(z[test]@approximate,y[test]),
                 dense_state_bytes=8*((2*width+1)**2+(2*width+1)*10)))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixtures')
    parser.add_argument('--output',type=Path,default=Path('repair.json'))
    args=parser.parse_args()
    base=locate(args.fixtures)
    lut=table(HX())
    data={}
    for tag in ('trained_raw','trained_anchored_folded'):
        x,y,r,w,ref=load(base,tag)
        packet=checked(base,tag+".hcsnq")
        top,h,logits,stats=replay(x,w,r)
        compare(tag,y,logits,ref,stats)
        ids=np.empty(len(y),dtype=int)
        for j,(_,te) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(x,y)):
            ids[te]=j
        (level,speed,curvature),ms=timed(lambda:secants(top),9)
        rows=dict(level32=level,speed32=speed,curvature32=curvature,
                  mixed96=np.column_stack((level,speed,curvature)))
        result=dict(secant_ms=ms,folds=[])
        for f in range(5):
            item=dict(fold=f,native=closed(h,logits,y,ids,f,packet))
            for name,z in rows.items():
                item[name]=feature_eval(z,y,ids,f,lut)
            result['folds'].append(item)
        if tag=="trained_anchored_folded":
            result['scaling']=scaling(level,y,ids,lut)
        data[tag]=result
        print(tag,ms,flush=True)
    args.output.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
