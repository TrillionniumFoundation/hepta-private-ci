"""Development only. All 1,800 fit examples originate with the four fit sources."""
import numpy as np
import time,sys
from pathlib import Path
import rhythm as r
import corpus
from waveform import pin,from_wave
from assign import rank

def development(folder):
    train=corpus.fetch(folder,'trial')
    dev=corpus.fetch(folder,'held')
    other=[from_wave((folder/f'v{i:03d}.bin').read_bytes()) for i in range(120)]
    y=np.r_[corpus.labels('trial')[1],corpus.labels('held')[1],np.tile(np.arange(10),12)]
    return train+dev+other,y


def solve(x,y,reg=.15,width=1.):
    k=x[:1800]@x[:1800].T
    c=np.linalg.solve(.1+width*k+k*k+reg*np.eye(len(k)),np.eye(10)[y[:1800]])
    k=x[1800:]@x[:1800].T
    return (.1+width*k+k*k)@c


def score(scores,y):
    d,s,m=rank(scores)
    correct=d==y[1800:]
    return [int(t.sum())for t in (correct[:500],correct[500:1000],correct[1000:])]+[int((scores[np.arange(len(scores)),y[1800:]]-scores.mean(1)).mean()*1000)]


def grids(spec,y,variants):
    for key,kw in variants.items():
        t=time.monotonic()
        seq=np.stack([r.drive(a,**kw) for a in spec])
        h=r.expose(seq)
        result={}
        for name,z in [('raw',seq),('pair',h)]:
            for span in (0,1,2):
                z1=r.vectors(z,span)
                result[f'{name}{span}']=score(solve(z1,y),y)
        print(key,round(time.monotonic()-t,2),result,flush=True)


OPTIONS={'default':{},'plain':dict(g=0.),'warp':dict(g=1.),'warp2':dict(g=2.),'anchor':dict(anchor=3.),
         'lifter':dict(lifter=.35),'lifter8':dict(lifter=.8),'log2':dict(compress=.15),
         'norm25':dict(norm=.25),'norm95':dict(norm=.95),'grid':dict(dct=False),'n6':dict(n=6),'n12':dict(n=12)}

if __name__=='__main__':
    old=Path(sys.argv[1])
    waves,y=development(old)
    t=time.monotonic()
    spec=[r.analyse(w) for w in waves]
    print('front',len(waves),round(time.monotonic()-t,2),flush=True)
    grids(spec,y,OPTIONS)
