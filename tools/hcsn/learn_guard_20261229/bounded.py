"""Analytic local-credit edits with an exact Q24 output envelope."""
from pathlib import Path
from fractions import Fraction
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'learn_real_20261229'))
from run import Q,F,trace,clip,train,edit,mul,check,sha
import numpy as np

INDEX=np.asarray([1024]+list(range(16,1024,32)))
ARMS=['paired','empty','reverse','shift','wrong','unfiltered','unbounded','legacy']


def toward_zero(a,b):
    return (-1 if a<0 else 1)*(abs(a)//b)


def q24(x):
    check(np.all(np.isfinite(x)) and float(np.max(np.abs(x)))<=8.,'Q24 operand')
    return np.rint(x.astype(float)*Q).astype('<i8')


def credit(h,scores,states,observations,arm):
    check(h.shape==(8,1024) and scores.shape==(8,28) and len(states)==len(observations)==8,'prefix')
    check(arm in ARMS[:7],'unsupported estimator')
    p=[clip(s[8]) for s in scores]
    residuals=[int(observations[j+1])*Q-p[j] for j in range(7)]
    errors={'empty':[0]*7,'reverse':residuals[::-1],'shift':residuals[3:]+residuals[:3],
            'wrong':[-v for v in residuals]}.get(arm,residuals)
    total=[0]*len(INDEX)
    elig=[]
    for j,e in enumerate(errors):
        slow=clip(toward_zero(int(states[j][8]),F))
        s=Q if arm=='unfiltered' else Q-abs(p[j]-slow)
        values=[Q]+[int(x) for x in h[j,INDEX[1:]]]
        d=max(sum(v*v for v in values),(Q*sum(map(abs,values))+2)//3)
        g=[toward_zero(v*s*Q,d) for v in values]
        check(sum(map(abs,g))<=3*Q,'eligibility bound')
        elig.append(g)
        for i,v in enumerate(g):
            total[i]+=mul(mul(v,Q//8),e)
    limited=[max(-Q//4,min(Q//4,x)) for x in total]
    l1=sum(map(abs,limited))
    if l1>Q//2:
        limited=[toward_zero(v*(Q//2),l1) for v in limited]
    check(sum(map(abs,limited))<=Q//2 and max(map(abs,limited))<=Q//4,'trust')
    return limited,elig,errors


def bound(h,delta):
    check(delta.shape==(33,) and h.shape==(8,1024),'bound dimension')
    check(np.abs(h).max()<=8*Q and np.abs(delta).max()<=Q,'integer bound operands')
    absolute=np.abs(delta)
    per=(np.abs(h[:,INDEX[1:]])@absolute[1:]+Q-1)//Q+absolute[0]
    universal=8*sum(map(int,absolute[1:]))+int(absolute[0])
    return universal,per


def proposal(base,delta,exponent):
    check(len(delta)==33 and type(exponent) is int and 0<=exponent<=24,'binary scale')
    row=base.copy()
    row[INDEX]=(base[INDEX].astype(float)+np.asarray(delta,dtype=float)/(Q*(1<<exponent))).astype('<f4')
    return row


def choose(base,delta,h,p,constrain):
    current=q24(base[INDEX])
    tolerance=np.minimum(np.clip(p,0,Q),Q-np.clip(p,0,Q))//2
    for k in (range(25) if constrain else range(1)):
        row=proposal(base,delta,k)
        diff=q24(row[INDEX])-current
        global_bound,local=bound(h,diff)
        if constrain and (global_bound>Q//8 or np.any(local>tolerance)):
            continue
        if not np.any(diff):
            break
        return row,k,global_bound,local
    return base.copy(),None,0,np.zeros(8,dtype='<i8')


def build(base,h,scores,state,y):
    pack=[]
    raw=[]
    cert=[]
    for name in ARMS[:7]:
        delta,elig,errors=credit(h,scores,state,y,name)
        row,exponent,universal,local=choose(base,delta,h,scores[:,8],name!='unbounded')
        pack.append(row)
        raw.append((delta,elig,errors))
        cert.append((exponent,universal,local))
    check(raw[0][0]==[-v for v in raw[4][0]],'sign pre-projection')
    check(raw[0]==raw[6],'unbounded source')
    check(np.array_equal(pack[1],base),'empty feedback')
    check(raw[0][1]==raw[2][1]==raw[3][1],'same eligibility')
    legacy=train(y,scores,state)[0]
    pack.append(edit(base,legacy))
    return np.asarray(pack),raw,cert
