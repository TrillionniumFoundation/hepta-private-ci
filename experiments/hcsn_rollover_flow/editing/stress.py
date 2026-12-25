"""Paired out-of-fold diagnostics and precision checks for the exploratory secants."""
import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[v]="1"

from pathlib import Path
import argparse
import json
import numpy as np
from scipy.linalg import cho_solve, cho_factor
from scipy.spatial.distance import cdist
from scipy.stats import binomtest
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits
from replay import load, locate, replay, compare
from repair import secants
from study import SEED, normalize, add_bias
from local import acc


def evaluate(x, y, ids, tune):
    pred=np.zeros_like(y)
    correct=[]
    choices=[]
    for f in range(5):
        test=ids==f
        guard=ids==(f+1)%5
        choices_here=[(.5,.1)]
        if tune:
            grid=[(g,l) for g in (.25,.5,1.) for l in (.01,.1)]
            train=~test&~guard
            z=add_bias(normalize(x,train))
            a=cdist(z[train],z[train],"sqeuclidean")
            b=cdist(z[guard],z[train],"sqeuclidean")
            scores=[]
            for g,l in grid:
                k=np.exp(-g*a)
                np.fill_diagonal(k,1+l)
                w=cho_solve(cho_factor(k),np.eye(10)[y[train]])
                scores.append(acc(np.exp(-g*b)@w,y[guard]))
            choices_here=[grid[np.argmax(scores)]]
        gamma,penalty=choices_here[0]
        choices.append([gamma,penalty])
        train=~test
        z=add_bias(normalize(x,train))
        k=np.exp(-gamma*cdist(z[train],z[train],"sqeuclidean"))
        np.fill_diagonal(k,1+penalty)
        w=cho_solve(cho_factor(k),np.eye(10)[y[train]])
        pred[test]=(np.exp(-gamma*cdist(z[test],z[train],"sqeuclidean"))@w).argmax(1)
        correct.append(int(np.sum(pred[test]==y[test])))
    return pred==y,dict(correct=sum(correct),folds=correct,hyper=choices)


def paired(a,b):
    wins=int(np.sum(a&~b))
    losses=int(np.sum(~a&b))
    return dict(wins=wins,losses=losses,
                descriptive_mcnemar_p=float(binomtest(wins,wins+losses).pvalue) if wins+losses else 1.)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixtures')
    parser.add_argument('--output',type=Path,default=Path('stress.json'))
    args=parser.parse_args()
    data={}
    for tag in ('trained_raw','trained_anchored_folded'):
        x,y,r,w,ref=load(locate(args.fixtures),tag)
        top,h,logits,stats=replay(x,w,r)
        compare(tag,y,logits,ref,stats)
        ids=np.empty(len(y),dtype=int)
        for j,(_,te) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(x,y)):
            ids[te]=j
        contiguous=np.repeat(np.arange(5),len(y)//5)
        result={}
        level,speed,curvature=secants(top)
        variants=dict(input40=x.reshape(len(x),-1),level=level,speed=speed,curvature=curvature,
              coordinates16=x[:,:,:2].reshape(len(x),-1),
              transport32=secants(top.astype(np.float32).astype(float))[2],
              transport16=secants(top.astype(np.float16).astype(float))[2])
        for key,groups,tune in [('stratified',ids,False),('contiguous',contiguous,False),
                               ('stratified_nested',ids,True)]:
            scores={}
            summaries={}
            for name,rows in variants.items():
                if tune and name not in ('input40','curvature','coordinates16'):
                    continue
                scores[name],summaries[name]=evaluate(rows,y,groups,tune)
            for name in scores:
                if name!='curvature':
                    summaries[name]['curvature_vs_this']=paired(scores['curvature'],scores[name])
            result[key]=summaries
            print(tag,key,{k:v['correct'] for k,v in summaries.items()},flush=True)
        data[tag]=result
    args.output.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
