"""Exact residual search over semantic feature codes, no corpus dependencies."""
from pathlib import Path
from itertools import permutations,product
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from life_capture import E,L,dot,digest
def bits(x):return tuple((x>>j)&1 for j in range(11))
def permits(head,cue,x):
    if not 2048<=x<4096:return False
    if head=='E':
        cur,past,future,recent,ending,born,repeat,stable,source,proxy,terminal=bits(x)
        if not (past and recent) or (cur and proxy) or (terminal and future):return False
        if (born or source) and not future:return False
        if cue=='D':return bool(cur and ending)
        if cue=='R':return not ending
        if cue=='M':return not ending and bool(cur or proxy)
    if head=='L':
        direct,agree,confirm,recent,mentions,unique,prior,displaced,visible,typed,near=bits(x)
        if cue=='D':return True # hidden whenever E is negative
        if agree and typed:return False
        if cue=='R':return bool(recent and (mentions or prior) and not displaced)
        if cue=='M':return bool(not direct and recent and mentions and not displaced)
    raise ValueError('head or cue')
POLICY={'E':{'D':-1,'R':1,'M':1},'L':{'R':1,'M':-1}}
def domain():
    report={}
    for head,w in (('E',E),('L',L)):
        report[head]={}
        for cue,s in POLICY[head].items():
            grid=[(s*dot(w,x),x)for x in range(2048,4096)if permits(head,cue,x)]
            m,x=min(grid)
            report[head][cue]=dict(compatible=len(grid),sign=s,minimum=m,witness=x,
                                   score=dot(w,x),required=1-m)
    return report

def feasible(row,spec,code):
    return all(r['sign']*sum(v for i,v in enumerate(row)if code[c]>>i&1)>=r['required']
               for c,r in spec.items())
def verify_all(w,stage,code,coef):
    for x in range(2048,4096):
        old=dot(w,x)
        assert old%2 and old+dot(coef,0)==old
        for c,s in POLICY[stage].items():
            if permits(stage,c,x):assert s*(old+dot(coef,code[c]))>=1
def search():
    D=domain()
    # Nonzero D,R,M require mutually distinct effects, ordinary code is zero.
    # Include all even coefficients in the box enclosing every potential improvement.
    # The explicit feasible costs <=116 guarantee that a strictly cheaper L1 or
    # shared-mass candidate has every individual weight strictly below 116.
    bound=116
    coef=tuple(product(range(-bound,bound+1,2),repeat=2))
    results=[]
    for a,b,c in permutations((1,2,3)):
        code=dict(D=a,R=b,M=c)
        witnesses={}
        for h,spec in D.items():
            options=[q for q in coef if feasible(q,spec,code)]
            if options:
                v=min(options,key=lambda t:(sum(map(abs,t)),t))
                witnesses[h]=v
        if len(witnesses)!=2:
            assert a==3
            results.append(dict(code=code,possible=False))
            continue
        u,v=witnesses['E'],witnesses['L']
        charge=sum(map(abs,(*u,*v)))
        # For these code assignments the minimum absolute value for each coordinate
        # is achieved simultaneously by the minimizing pair. Verify componentwise.
        for head,sol in witnesses.items():
            for w in coef:
                if feasible(w,D[head],code):
                    assert all(abs(s)<=abs(y) for s,y in zip(sol,w,strict=True))
        shared=sum(max(abs(i),abs(j))for i,j in zip(u,v,strict=True))
        verify_all(E,'E',code,u);verify_all(L,'L',code,v)
        results.append(dict(code=code,possible=True,E=u,L=v,absolute=charge,shared=shared))
    selected=min((r for r in results if r['possible']),key=lambda r:(r['absolute'],r['code']['D']))
    assert selected==dict(code={'D':1,'R':2,'M':3},possible=True,E=(-28,28),L=(-30,6),absolute=92,shared=58)
    separate=dict(code={'D':1,'R':2,'M':4},E=(-28,6,0),L=(0,6,-24),absolute=64,shared=58)
    for h,w in (('E',E),('L',L)):
        verify_all(w,h,separate['code'],separate[h])
    return dict(domain=D,assignments=results,chosen=selected,one_hot=separate,bound=bound,
                tested_per_head=len(coef),source=digest(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(search(),sort_keys=True,separators=(',',':')))
