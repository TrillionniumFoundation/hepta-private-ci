"""Distinguish histories under LIFO continuation and arbitrary point correction."""
import json
import numpy as np
from clock import H,load,minimize,require

def count(levels):
    layers=minimize(levels)
    lifo=np.zeros(1,dtype='u4')
    summary=[]
    for k,(rows,inv) in enumerate(layers):
        n=3**k
        if k:
            stack=np.column_stack((np.repeat(lifo,3),inv))
            _,lifo=np.unique(stack,return_inverse=True,axis=0)
            lifo=lifo.reshape(-1)
        summary.append(dict(age=k,histories=n,forward=len(rows),forward_and_undo=int(lifo.max())+1))
    return summary

def check():
    bank=load()
    levels=bank.levels()
    rows=count(levels)
    # Digits surrounded by zeros remain distinguishable in each lag.
    gain=[]
    checked=0
    for age in range(1,H+1):
        for keep in range(1,age+1):
            n=3**age
            span=3**(age-keep)
            expected=levels[age][np.arange(3)*span]
            require(np.array_equal(expected,levels[age-keep+1][np.arange(3)*span]))
            require(len(np.unique(expected))==3)
            if age==H:gain.append(dict(tick=keep,impulse=expected.tolist()))
            original=np.arange(n,dtype='u4')
            revised=original.copy()
            for idx in range(1,age+1):
                if idx==keep:continue
                base=3**(age-idx)
                revised-=((revised//base)%3)*base
            require(np.array_equal(levels[age][revised],expected[(original//span)%3]))
            checked+=len(original)
    # Public API on both replacement values for every position and every input symbol.
    tested=0
    for keep in range(1,H+1):
        for v in range(3):
            for write in range(3):
                state=bank.open(1)
                for k in range(1,H+1):state=state.step([v if k==keep else 2])
                fresh=state.change(0,keep,write)
                require(fresh.change(0,keep,v)==state)
                for k in range(1,H+1):
                    if k!=keep:fresh=fresh.change(0,k,0)
                require(int(fresh.gain()[0])==gain[keep-1]['impulse'][write])
                tested+=1
    triples=levels[-1].reshape(-1,3)
    last=np.flatnonzero((np.diff(triples,axis=1)==0).any(axis=1))
    require(last.tolist()==[3**9-1] and rows[-2]['forward_and_undo']==3**9)
    witness=dict(prefix='2'*9,append_012=triples[-1].tolist())
    return dict(layers=rows,undo_collision=witness,all_impulses=gain,per_prefix_separation_checks=checked,
        edits_checked=tested,independent_912_column_lower_bits=(3**(912*H)-1).bit_length(),
        stored_912_column_bits=912*16)

if __name__=='__main__':print(json.dumps(check(),sort_keys=True,indent=1))
