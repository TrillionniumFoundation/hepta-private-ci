"""Post-hoc matched comparisons, including the integer-accumulator baseline."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sender.compare import readout
from sparse.packet import BUDGETS
from sparse.channel import settings,transmit
from sparse.evaluate import save_results
from .certificate import recover_parameters
from .counter import cumulative
from .study import HERE,VARIANTS,MODES

PAIRS=tuple((f'{size}/hx/{v}',f'{size}/{mode}/{v}')for size in (48,75)for v in VARIANTS
            for mode in ('integer','leak'))+tuple((f'{size}/{mode}/{v}','raw')
            for size in (48,75)for v in VARIANTS for mode in ('hx','integer'))


def run(root,out):
    x,y,actor=data(root)
    n=PREFIX
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    table=read(out/'parameters.csv')
    scores={'raw':readout(x,y[:n])}
    target=y[n:].argmax(1)
    raw=scores['raw'].argmax(1)
    rows=[]
    for b in BUDGETS:
        for m in MODES:
            w=settings(x[:n],m,b[1],k)
            for v in VARIANTS:
                theta,t,q=recover_parameters(table,m,b,v,'reference')
                size=20+(11*b[2]+7)//8
                if m=='dpcm':
                    z=cumulative(x,k,w*np.exp(t),b,np.exp(theta))[0]
                    name=f'{size}/integer/{v}'
                else:
                    z=transmit(x,m,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))[0]
                    name=f'{size}/{m}/{v}'
                scores[name]=readout(z,y[:n])
                lab=scores[name].argmax(1)
                rows.append(dict(model=name,correct=np.sum(lab==target),changed=np.sum(raw!=lab),
                         fixed=np.sum((raw!=target)&(lab==target)),lost=np.sum((raw==target)&(lab!=target))))
    save(out/'decisions.csv',rows)
    save_results(out,'control_',scores,y[n:],actor[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    run(args.root,args.output)
