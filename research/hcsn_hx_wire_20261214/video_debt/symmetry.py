"""Exploratory paired matching. Learn interactions by a closed-form kernel solve."""
import argparse
from time import perf_counter,thread_time
from pathlib import Path
import json
import numpy as np

from .run import inputs,parts,network,CFG,ROOT


def fold_features(data,task,fold,kind,seed):
    v,a,labels=data
    v=v[:,1:3]
    a=a.transpose(1,0,2,3)
    train_ids,dev_ids,test_ids=parts(fold)
    actors=labels[:,-1]
    selected=np.isin(actors,train_ids)
    def norm(x,reference):
        z=reference[selected]
        return (x-z.mean((0,1)))/(z.std((0,1))+1e-6)
    v,a=norm(v,v),norm(a,a[0])

    def encode(x,offset):
        if kind in ('raw','clock'):
            return x.reshape(len(x),-1)
        p,run=network(kind,x.shape[-1],seed+offset)
        return run(p,x)[1]

    def contrast(x,offset):
        h=encode(x,offset)
        if task=='order':
            return h-encode(x[:,::-1],offset)
        return h[::2]-h[1::2]

    X=contrast(v,0)
    Y=contrast(a[0],2000)
    cases={'main':Y}
    if task=='order':
        cases.update(other=Y[np.arange(len(Y))^1],minus=contrast(a[1],2000),plus=contrast(a[2],2000))
    else:
        actors=actors[::2]
    masks=[np.isin(actors,ids) for ids in (train_ids,dev_ids,test_ids)]
    return X,cases,actors,masks


def solve(data,task,fold,kind,seed):
    start,clock=perf_counter(),thread_time()
    x,ys,g,(tr,dev,test)=fold_features(data,task,fold,kind,seed)
    y=ys['main']
    xx=x@x[tr].T
    yy=y@y[tr].T
    gram=(xx*yy)[tr]
    factor=max(1e-12,np.trace(gram)/len(gram))
    best=np.inf
    for lam in CFG['ridge']:
        if kind=='clock':
            # Independent chronological directions. There is no information
            # about whether *these* two signals originate in one recording.
            def solve_clock(m):
                k=m[tr]
                reg=lam*np.trace(k)/len(k)
                return np.linalg.solve(k+reg*np.eye(len(k)),np.ones(len(k)))
            w=(solve_clock(xx),solve_clock(yy))
            margin=(xx[dev]@w[0])*(yy[dev]@w[1])
        else:
            w=np.linalg.solve(gram+lam*factor*np.eye(len(gram)),np.ones(len(gram)))
            margin=(xx[dev]*yy[dev])@w
        ce=float(np.logaddexp(0,-2*margin).mean())
        if ce<best:
            best,choice,selected=ce,lam,w
    scores={}
    for key,z in ys.items():
        zz=z[test]@y[tr].T
        if kind=='clock':
            margin=(xx[test]@selected[0])*(zz@selected[1])
        else:
            margin=(xx[test]*zz)@selected
        right=(margin>0).astype(float)+.5*(margin==0)
        score=[float(right[g[test]==u].sum()) for u in sorted(set(g[test]))]
        scores[key]=score
    return dict(choice=choice,counts=scores,cpu=thread_time()-clock,wall=perf_counter()-start)


def run(data):
    result={}
    for task in ('order','take'):
        rows=[]
        for fold in range(6):
            ids=sorted(map(int,parts(fold)[2]))
            people=data[2][:,-1]
            if task=='take':
                people=people[::2]
            section=dict(fold=fold,actors=ids,n=[int((people==g).sum()) for g in ids],models={})
            kinds=['raw','debt','tangent','leak']+(['clock'] if task=='order' else [])
            for kind in kinds:
                seeds=[13] if kind in ('clock','raw') else CFG['seeds']
                section['models'][kind]=[solve(data,task,fold,kind,s) for s in seeds]
            rows.append(section)
        result[task]=rows
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('features',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(run(inputs(args.features)),separators=(',',':'),allow_nan=False)+'\n')
