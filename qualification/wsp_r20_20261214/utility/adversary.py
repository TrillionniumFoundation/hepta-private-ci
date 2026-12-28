"""Numerical lower witness plus directed integer bounds for the worst-law problem."""
import ctypes as ct
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import law

UNIT=2**24

def build(stem="adversary"):
    with tempfile.TemporaryDirectory() as t:
        so=Path(t)/'upper.so'
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',
                        str(Path(__file__).with_name(stem+'.cpp')),'-o',str(so)],check=True)
        f=getattr(ct.CDLL(str(so)),{'adversary':'robust','thin':'thin'}[stem])
        def arr(dt): return np.ctypeslib.ndpointer(dtype=dt,flags='C_CONTIGUOUS')
        f.argtypes=[ct.c_int]*4+[arr(np.int32)]*2+[arr(np.int64)]*2
        f.restype=None
    return f

def check(solve,events,n,eps,stem='adversary'):
    if not __debug__: raise ValueError('requires assertions')
    max_n,den={'adversary':(128,10000),'thin':(16384,1000000)}[stem]
    assert len(events)==36
    assert isinstance(n,int) and 2<=n<=max_n and 2*(4*UNIT)%n==0
    assert isinstance(eps,int) and 0<=eps<=den
    for states,rewards in events:
        assert states.ndim==1 and rewards.shape==(len(states),2)
        assert np.issubdtype(states.dtype,np.integer) and ((states>=0)&(states<9)).all()
    z=np.concatenate([s for s,r in events]).astype(np.int32)
    r=np.concatenate([r for s,r in events])
    assert r.shape==(len(z),2) and np.isfinite(r).all()
    ptr=np.cumsum([0]+[len(s) for s,r in events],dtype=np.int32)
    assert np.max(np.diff(ptr))<=305 and np.min(np.diff(ptr))>0
    r=np.ceil(r.clip(-8,8)*UNIT).astype(np.int64)
    out=np.full((40,9,3,3),-10*UNIT,dtype=np.int64)
    solve(40,9,n,eps,ptr,z,r,out)
    wait=out[:,:,:,0]
    exercise=out[:,1:,1:,1:]
    assert wait.min()>=0 and exercise.min()>=-4*UNIT
    return dict(n=n,eps=eps,max_wait=int(wait.max()),max_exercise=int(exercise.max()),
                by_slot=[int(exercise[i::4].max()) for i in range(4)],
                max_root=int(out[0,:,2,:].max()),all_zero=bool(max(wait.max(),exercise.max())==0))

def lower(events):
    # A single terminal action preceded and followed only by WAIT.
    info=[]
    from fractions import Fraction as F
    for j,(s,r) in enumerate(events):
        if j%9==0: continue
        for a in range(2):
            x=[F(float(y)) for y in r[:,a].clip(-4,4)]
            mu=sum(x)/len(x)
            if mu<=0: continue
            threshold=mu/(mu-min(x)) if min(x)<0 else F(1)
            info.append(dict(slot=j//9,state=j%9,action=1-2*a,mean=float(mu),count=len(s),
                        floor=float(min(x)),exact=str(threshold),threshold=float(threshold)))
    return sorted(info,key=lambda d:-d['threshold'])

def main(d,grid,stem='adversary'):
    events,_=law.empirical(d,'joint')
    solve=build(stem)
    rec=dict(unit=UNIT,denominator=10000 if stem=="adversary" else 1000000,witness=lower(events),upper=[])
    for n,eps in grid:
        info=check(solve,events,n,eps,stem)
        print(info,file=sys.stderr,flush=True)
        rec['upper'].append(info)
    return rec

if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    grid=[list(map(int,s.split(','))) for s in sys.argv[2:]]
    print(json.dumps(main(law.load(sys.argv[1]),grid),indent=2,allow_nan=False))
