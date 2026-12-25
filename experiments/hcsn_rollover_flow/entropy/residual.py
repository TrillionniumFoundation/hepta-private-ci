"""Post-fit verification without using any gradient-trained head."""
from .study import HERE, load, design, np, save, TOL
from .check import read, split
from pathlib import Path
import argparse


def certify(root,out):
    direct=[r for r in read(out/'validation.csv') if r['method'] in ('write','ray')]
    rows=[]
    for (task,seed),batch in split(direct,'task','seed').items():
        x,y,_,n,t=load(root,task,int(seed))
        labels=np.eye(y.shape[1])[y[:n].argmax(1)]
        d,_,_=design(x[:t],labels,n,task,int(seed),False)
        for r in batch:
            lam=r['lam']
            _,_,(obj,grad,gap)=d.write(lam,r['method']=='ray')
            assert abs(obj-r['objective'])<1e-9 and abs(gap-r['own_gap'])<1e-7
            v=d.factor(lam)[0](grad)
            lo=(v*v).sum()/d.c
            assert lo<=gap+1e-12
            rows.append(dict(task=task,seed=int(seed),method=r['method'],lam=lam,
                             selected=int(r['own']),residual_lo=lo,residual_hi=gap))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--out',type=Path,default=HERE)
    a=p.parse_args()
    rows=certify(a.root,a.out)
    save(a.out/'residual.csv',rows)
    for (method,),rs in split(rows,'method').items():
        print(method,'pass',sum(r['residual_hi']<=TOL for r in rs),
              'fail',sum(r['residual_lo']>TOL for r in rs),
              'minimum selected lower',min(r['residual_lo'] for r in rs if r['selected']))
