"""Exact feasibility of both directions, without any PRICE logits or new outcomes."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'chronology'),str(ROOT/'utility')]
from bi5_r13 import build
import law

M=(-13,-6,-2,0,2,6,13)
V=(-4,-4,-2,0,2,4,4)
ZERO=Q(0)
FEE=Q(1,10)
G=Q(15,16)

def dot(v,w):
    return sum(a*b for a,b in zip(v,w,strict=True))
def params(B):
    return sum(B[2:5]),dot(B,V)
def gap(B,a,row):
    x,y=row
    L,D=params(B)
    return 4*a-L*x-y-abs(D)
def sharp(B,a,rows):
    """Infimum TV at fixed alpha and total beta mass. Scope restricted via assertions."""
    L,D=params(B)
    assert D<0 and len(B)==7 and min(B)>0
    assert rows and all(0<x<2 and 0<=y<4*a for x,y in rows)
    r=max([ZERO]+[L-(4*a-y)/x for x,y in rows])
    H=max([ZERO]+[-gap(B,a,i) for i in rows])
    if r:
        bound=max(r,(-D+2*r)/8)
    else:
        bound=H/8
    # Finite construction. A central move out of class -2 gives maximal
    # directional benefit until the balance can be set to zero directly.
    P=list(B)
    if r:
        if r<=B[2]:
            P[2]-=r
        else:
            for k in (2,3,4):
                P[k]-=B[k]*r/L
        t=dot(P,V)
        right=min(r,(4*r-t)/8)
        assert 0<=right<=r
        P[5]+=right
        P[1]+=r-right
        assert dot(P,V)<=0
    rest=bound-r
    assert rest>=0
    P[1]-=rest
    P[5]+=rest
    assert min(P)>0 and sum(P)==sum(B) and sum(abs(p-q) for p,q in zip(P,B))==2*bound
    assert all(gap(P,a,i)>=0 for i in rows)
    if bound:
        assert min(gap(P,a,i) for i in rows)==0
    # From boundary to strictly feasible. Interpolate with a symmetric tail law.
    # Choose positive finite softmax witnesses by a further small mixture.
    eps=Q(1,10**7)
    P=[p*(1-eps)+(sum(B)*eps/2 if j in (1,5) else 0) for j,p in enumerate(P)]
    assert sum(B)==sum(P) and min(P)>0
    tv=sum(abs(p-q) for p,q in zip(P,B))/2
    assert tv<bound+eps
    low=min(gap(P,a,i) for i in rows)
    assert low>0
    delta=min(low/(16*a),Q(1,8))
    def score(B,i,s,j):
        x,y=i
        u=[min(4,max(-4,s*m-x)) for m in M]
        return dot(B,u)-y+a*((1-delta)*u[j]+delta*sum(u,Q(0))/7)
    margin=min(min(score(P,i,s,j),score(P,i,s,j)-score(P,i,-s,j))
          for i in rows for s,j in [(1,6),(-1,0)])
    assert margin>0
    return dict(inf=float(bound),central=float(r),strict_tv=float(tv),strict_margin=float(margin))

def measure(B,a,rows):
    L,D=params(B)
    vals=[]
    for x,y in rows:
        assert 0<x<2
        both=[]
        for s in (1,-1):
            u=[min(4,max(-4,s*m-x)) for m in M]
            high=dot(B,u)+a*max(u)-y
            assert high==s*D-L*x+4*a-y
            both.append(high)
        vals.append(both)
    call,put=zip(*vals)
    # Mixture family uses the beta vector rescaled proportionally to 1-alpha.
    scale=sum(B)+a
    def alpha(x,y):
        d=(abs(D)+x*L)/sum(B)
        return (d*scale+y)/(4+d)
    mass=[alpha(x,y) for x,y in rows]
    bounds=[sharp(B,a,[i])['inf'] for i in rows]
    return dict(pairs=len(rows),positive_call=sum(v>0 for v in call),positive_put=sum(v>0 for v in put),
                high_call=float(max(call)),high_put=float(max(put)),
                min_tv=min(bounds),median_tv=sorted(bounds)[len(bounds)//2],
                shared=sharp(B,a,rows),alpha_inf_any=float(min(mass)),alpha_inf_all=float(max(mass)))

def main(archive,ticks):
    d=law.load(archive)
    assert tuple(d['M'])==M
    V0=[[G*Q(float(x)) for x in row] for row in d['V']]
    assert all(x[0]==0 and 0<=x[1]<=x[2]<=4 for x in V0)
    a=Q(float(d['alpha']))
    B=list(map(lambda x:Q(float(x)),d['beta']))
    T=sum(B)+a
    L,D=params(B)
    assert abs(T-1)<Q(1,10**15)
    # Universal, even at zero spread and zero opportunity cost.
    h=D+4*a-FEE*L
    assert h+4*abs(T-1)<0
    root=(D+4*a)/L
    assert 0<root<FEE
    dd,meta=build(ticks/'2026/11/14','2026-12-14')
    hs=b''.join(bytes.fromhex(meta['hours'][str(k)]['sha256']) for k in range(5,16))
    assert hashlib.sha256(hs).hexdigest()=='64b555ce3c7b26604fcf6518ee2aaf3e4d0cd2a010f67845d928f38dd297a625'
    out=dict(L=float(L),D=float(D),alpha=float(a),roundoff=str(T-1),
             zero_spread_call_upper=float(h+4*abs(T-1)),zero_Q_cost_limit=float(root),
             zero_spread_zero_Q=measure(B,a,[(FEE,ZERO)]))
    allrows=[]
    clocks={}
    for key in 'YWXZA':
        rows=[]
        for j,c in zip(dd[key]['ix'],dd[key]['cost'],strict=True):
            assert c>=0
            v=V0[int(j)%4]
            rows.extend([(Q(float(c))+FEE-v[b-1],v[b]) for b in (1,2)])
        clocks[key]=measure(B,a,rows)
        allrows+=rows
    assert len(allrows)==242
    out['clocks']=clocks
    out['total']=measure(B,a,allrows)
    assert out['total']['positive_call']==0
    return out

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),allow_nan=False,indent=1))
