"""A repeated directly written HIA cell for exact decimal addition.

The visual scores are consumed frozen. A full end-to-end answer requires
correct digits, carry and all output positions including the last carry.
"""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import numpy as np
from sklearn.datasets import load_digits
from hia_q38 import CarryNative, CarryAssembly, Q, S
from signals import samples,fixture_audio
import organ


Z=(0,)*20
FILL=[[0,0,0,0,0]]*19
DIGITS=np.tile(np.eye(10,dtype=int),(2,1))
CLASS=np.arange(10)
# floor(ceil(S/10)*z/S) is exact for z=0,...,19.
DIV=[[0,0,(S+9)//10,0,0]]+FILL


def digit(engine,x,y,c):
    if x not in range(10) or y not in range(10) or c not in (0,1):
        raise ValueError('domain')
    # The semantic decimal carry is c. Arithmetic remainders of the divider
    # are scratch values and must not leak into a new digit.
    row=[[0,1,S//4,S//4,c*(S//Q)]]+FILL
    r,_=engine.step((4*int(x),4*int(y))+(0,)*30,row,Z)
    out,_=engine.step(r+(0,)*12,DIV,Z)
    return int(DIGITS[r[0]]@CLASS),out[0]


def decimal(engine,x,y,reset=False):
    c=0
    value=0
    for j,(left,right) in enumerate(zip(x,y,strict=True)):
        d,c=digit(engine,left,right,0 if reset else c)
        value+=d*10**j
    return value+c*10**len(x)


def number(digits):
    return sum(int(d)*10**j for j,d in enumerate(digits))


def trial(path,native):
    engine=CarryNative() if native else CarryAssembly()
    for x,y,c in product(range(10),range(10),range(2)):
        z,cc=digit(engine,x,y,c)
        if z+10*cc!=x+y+c or not (0<=z<10 and 0<=cc<=1):
            raise AssertionError('finite transition')
    if decimal(engine,[9]*1024,[1]+[0]*1023)!=10**1024:
        raise AssertionError('carry chain')
    rng=np.random.default_rng(122902)
    d=load_digits()
    order=rng.permutation(len(d.target))
    n=len(order)
    symbols=rng.integers(0,10,n)
    tones=np.array([organ.acoustic(samples(fixture_audio(int(v),i+7))).argmax()
                    for i,v in enumerate(symbols)])
    if np.any(tones!=symbols):
        raise AssertionError('input tone')
    y=d.target[order]
    with np.load(path,allow_pickle=False) as f:
        parts={k:f[k].argmax(1)[order] for k in ('parent','child','bypass','no_latent')}
    arms={**parts,'oracle_vision':y,'carry_reset':y}
    result={}
    for length in (1,2,4,8,16,32):
        count=n//length
        correct=dict.fromkeys(arms,0)
        for start in range(0,count*length,length):
            sl=slice(start,start+length)
            target=number(y[sl])+number(symbols[sl])
            for k,a in arms.items():
                output=decimal(engine,a[sl],tones[sl],reset=k=='carry_reset')
                correct[k]+=int(output==target)
                if k!='carry_reset' and ((output==target)!=np.array_equal(a[sl],y[sl])):
                    raise AssertionError('inconsistent digit criterion')
        result[length]=dict(total=count,correct=correct)
    return dict(backend=engine.backend,calls=engine.calls,finite_transitions=200,
        carry_stress_length=1024,seed=122902,tones_correct=n,results=result,
        frozen_prediction_sha256={k:sha256(s.astype('u1').tobytes()).hexdigest()
                                  for k,s in parts.items()},
        scope='Same permutation reused across lengths, no independent cohort claim.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('scores',type=Path)
    p.add_argument('--native',action='store_true')
    a=p.parse_args()
    print(json.dumps(trial(a.scores,a.native),indent=2))
