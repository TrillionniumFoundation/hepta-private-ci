"""Necessary finite-step conditions for strict short-window updates."""
from pathlib import Path
from fractions import Fraction as F
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_model as m
import r7_core as c
def necessary(case,ppm,steps):
    # Original reference and linear acceptance depend on final action only.
    # Relax net to an upper bound and cumulative loss to a lower bound.
    W=c.initial();B=c.bits(W)
    M,b=case.constraint(W,ppm,0)
    for i,((R,L,U,V),_)in enumerate(case.Y):
        M[8+i]=[x+u+v for x,u,v in zip(M[8+i],U,V)]
        b[8+i]=c.scaled(F(steps,10**6))
        M[12+i]=[-(x if bit else y)for bit,x,y in zip(B,R,L)]
        upper=c.N-sum(y if bit else x for bit,x,y in zip(B,R,L))
        b[12+i]=c.scaled(F(-upper,1000*c.N))
    M[-1]=list(map(sum,zip(*M[8:12])))
    b[-1]=c.scaled(F(steps*4,10**6))
    return M,b
def separate(case,ppm,steps):
    import numpy as np
    from r7_propose import farkas
    M,b=necessary(case,ppm,steps)
    A=np.array(M,dtype=float)*(1e8/c.N)
    B=np.array(b,dtype=float)*(1e8/c.N)
    return farkas(M,b,A,B)
