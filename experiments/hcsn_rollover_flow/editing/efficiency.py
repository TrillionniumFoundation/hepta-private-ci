"""Matched direct solves and iterative baselines with and without caching."""
import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[v]="1"

from pathlib import Path
import argparse
import json
import numpy as np
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits
from replay import load, locate, replay, compare
from repair import secants
from study import SEED, RIDGE, timed, design, table, HX, cost
from local import ridge, ridge_dual, cg, softmax_bp, acc


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixtures')
    parser.add_argument('--output',type=Path,default=Path('efficiency.json'))
    args=parser.parse_args()
    tag='trained_anchored_folded'
    x,y,r,w,ref=load(locate(args.fixtures),tag)
    top,_,logits,stats=replay(x,w,r)
    compare(tag,y,logits,ref,stats)
    train,test=next(StratifiedKFold(5,shuffle=True,random_state=SEED).split(x,y))
    def encode():
        return secants(replay(x[train],w,r)[0])[2]
    train_features,encode_ms=timed(encode,3)
    rows=secants(top)[2]
    lut=table(HX())
    target=np.eye(10)[y[train]]
    results=dict(tag=tag,fold=0,train=len(train),encode_ms=encode_ms,entries=[])
    for width in (128,512,1024):
        z=design(rows,train,SEED,lut,width)
        u,ms=timed(lambda:design(train_features,slice(None),SEED,lut,width),3)
        if not np.allclose(u,z[train],atol=1.e-9):
            raise ArithmeticError("feature extraction changed when isolating the training rows")
        ref,elapsed=timed(lambda:ridge(u,target,RIDGE),3)
        row=dict(width=2*width,map_ms=ms,max_dual_error=None)
        solvers=[('primal',lambda:ridge(u,target,RIDGE)),
                 ('dual',lambda:ridge_dual(u,target,RIDGE)),
                 ('cg12',lambda:cg(u,target,RIDGE,12)),
                 ('cg40',lambda:cg(u,target,RIDGE,40))]
        if width==128:
            solvers.append(('ce',lambda:softmax_bp(u,target,.1)))
        for key,fn in solvers:
            fitted,t=timed(fn,3)
            row[key]=dict(solve_ms=t,complete_ms_estimate=encode_ms+ms+t,
                          correct=int(round(len(test)*acc(z[test]@fitted,y[test]))))
            if key!='ce':
                row[key]['cost_ratio']=cost(u,target,fitted)/cost(u,target,ref)
            if key=='dual':
                row['max_dual_error']=float(np.max(np.abs(fitted-ref)))
                if row['max_dual_error']>1.e-8:
                    raise ArithmeticError('dual and primal ridge diverged')
        results['entries'].append(row)
        print(row,flush=True)
    args.output.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
