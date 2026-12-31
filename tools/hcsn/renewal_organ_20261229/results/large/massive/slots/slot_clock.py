"""Bilingual span lattice with authored temporal couplings. Only tokens enter the clock."""
from slot_terms import *
from hcsn.leased_stem_20261230.model import affine_coefficients
import numpy as np
CUE=set("at from until before after till by past around between alarm wake clock am pm noon 点 时 上 午 晚 早 闹 到".split())
NO=set("first last day days hours hour minute minutes seconds weeks week months years month next year for one on 次 号 月 年 分 小 周".split())
def make(backend):
    # Mirror the three input states. An unobserved cue gives exact equality.
    drive=np.array([-1.25,0.,1.25])
    f=affine_coefficients(drive,np.zeros(3),.52,.52)
    if backend=='ewma':
        f.update(db=np.full(3,np.exp(-.75*.52)),g=np.zeros(3),
            rb=(1-np.exp(-.75*.52))*np.array([0.,.5,1.]),
            da=np.zeros(3),ra=np.full(3,.5))
    rows=[tuple(float(f[k][i])for k in ('db','g','rb','da','ra'))for i in range(3)]
    def nextval(x,k):
        v,t=x
        db,g,rb,da,ra=rows[k]
        return (db*v+g*t+rb,da*t+ra)
    def direction(state):
        (a,b),(c,d)=state
        return a-c+(.5*(d-b)if backend!='ewma'else 0)
    init=((.5,.5),(.5,.5))
    def step(state,z):
        return nextval(state[0],1+z),nextval(state[1],1-z)
    unit=direction(step(init,1))
    need(unit>0,'response')
    def run(tokens):
        z=init;values=[0.]
        for word in tokens:
            if backend=='reset':z=init
            e=1 if word in CUE else -1 if word in NO else 0
            z=step(z,e)
            values.append(direction(z)/unit)
        return values
    return run,rows
CLOCKS={s:make(s)for s in ('reset','ewma','hcsn')}
def extract(text,which):
    words,idx=split(text)
    edges=list(atoms(words))
    if which=='simple':
        # Keep the first single proposal of each overlapping group, in declared order.
        used=set();ans=[]
        for l,r,k,w in edges:
            if w<1 or used.intersection(range(l,r)):continue
            used.update(range(l,r))
            ans.append([idx[l],idx[r],k])
        return sorted(ans)
    approx=which in CLOCKS
    if approx:
        run=CLOCKS[which][0]
        past=run(words)
        rev=run(words[::-1])[::-1]
    agenda=[[]for w in range(len(words)+1)]
    for l,r,k,w in edges:
        if k==T and w==-3:
            if approx:w+=round(7*past[l]+3*rev[r])
            if r<len(words)and words[r]in ('days','day','minutes','hours','weeks','month'):w-=15
        if k==D and w==13 and l>0 and words[l-1]in ('every','each','每'):w-=9
        if w>0:agenda[r].append((l,w,k))
    best=[(0,[])]
    for r in range(1,len(agenda)):
        choice=best[-1]
        for l,w,k in agenda[r]:
            candidate=(best[l][0]+w,best[l][1]+[[idx[l],idx[r],k]])
            # Exact additive score; deterministic shortest proposal list on ties.
            if (candidate[0],-len(candidate[1]))>(choice[0],-len(choice[1])):choice=candidate
        best.append(choice)
    return best[-1][1]
