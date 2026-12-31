"""Only the two event tests are editable. Weights are Q20 signed integers."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'async_patch'),str(HERE.parent/'async_memory')]
from async_bound import matrices,cover,S,Q,ETA,fixed,LINES,D,need
BASE=tuple(tuple(round(F(x,4096))*4096 for x in row)for row in LINES)
# Independent alternative for testing non-commuting simultaneous admissibility.
def edit(rows,r,changes):
    parts=[list(w)for w in rows]
    for j,v in changes.items():parts[r][j]+=v
    return tuple(map(tuple,parts))
def canonical(rows):
    items=tuple(tuple(q)for q in rows)
    need(len(items)==2 and all(len(q)==6 for q in items),'shape')
    need(all(type(v)is int and abs(v-u)<=2048 and (v-u)%32==0
             for q,j in zip(items,BASE)for v,u in zip(q,j)),'component budget')
    need(items[0][3]==0 and all(sum(abs(v-u)for v,u in zip(q,j))<=4096 for q,j in zip(items,BASE)),'row budget')
    return items
def dump(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(x):return sha256(dump(x).encode()).hexdigest()
def key(rows):return sha(['hepta-local-patch-v1',canonical(rows)])
def changed(a,b):return [(i,j)for i in range(2)for j in range(6)if a[i][j]!=b[i][j]]
def terms(x):return tuple(int(v*Q)for v in x)+(Q,)
def score(row,x):return sum(v*z for v,z in zip(row,terms(x),strict=True))
def decide(rows,x,q):
    one,zero=[score(row,x)>=0 for row in rows]
    event=1 if one else 0 if zero else 2
    return q if event==2 else 2*(q%2)+event,event
def merge(base,left,right):
    out=[]
    for u,v,w in zip(base,left,right):
        row=[]
        for a,b,c in zip(u,v,w):
            if a!=b and a!=c and b!=c:raise ValueError('competing weight')
            row.append(c if b==a else b)
        out.append(row)
    return canonical(out)
class Rejected(ValueError):pass
class Cover:
    def __init__(self,rows):
        self.maps=[[[fixed(x)for x in r]for r in m]for m in matrices(rows)]
        self.E,_=cover(self.maps,fixed(ETA))
    @lru_cache(None)
    def prove(self,index,w):
        # Signed margin 8 raw Q20 units. The input truncation error is below 1.
        need(sum(map(abs,w[:-1]))<Q and sum(map(abs,w))*Q<2**63,'score headroom')
        count=0;depth=0
        def visit(i,p,c,d,path):
            nonlocal count,depth
            count+=1
            if count>150000:raise Rejected('proof budget')
            path=str(i)+path;depth=max(depth,len(path))
            R=self.maps[i]
            c=c*S+sum(a*r[-1]for a,r in zip(p,R))-fixed(ETA)*sum(map(abs,p))
            p=[sum(x*r[j]for x,r in zip(p,R))for j in range(D)]
            d*=S
            def enough(box):
                l,h=box
                return c*S+sum(a*(v if a>=0 else u)for a,v,u in zip(p,l,h))>=8*d*S
            if not enough(self.E[0]):raise Rejected('margin '+path)
            if all(enough(e)for e in self.E[1:]):return
            if depth>18:raise Rejected('depth')
            for k in range(3):visit(k,p,c,d,path)
        for t in ([1,0,2]if index==0 else [0,2]):
            eps=1 if t==1-index else -1
            visit(t,[eps*x for x in w[:-1]],eps*w[-1],1,'')
        return dict(row=index,nodes=count,depth=depth,signed_raw_margin=8)
    def require(self,old,candidate,all_rows=False):
        candidate=canonical(candidate)
        jj=range(2)if all_rows else [k for k in range(2)if old[k]!=candidate[k]]
        return [self.prove(i,candidate[i])for i in jj]
def learn(cover,rows,x,previous,observed,truth,ray):
    """A delayed supervised error permits a bounded search on ONE predeclared direction."""
    need(observed==decide(rows,x,previous),'observation')
    emitted,detected=observed
    gold=previous if truth==2 else (previous%2)*2+truth
    if emitted==gold or detected==truth:raise Rejected('no observed error')
    r=0 if 1 in (truth,detected)else 1
    slope=1 if truth==1-r else -1
    direction={'bias':{5:1},'tilt':{0:24,3:13}}[ray]
    rejected=[]
    for k in range(1,65):
        changes={j:slope*k*32*v for j,v in direction.items()}
        if max(map(abs,changes.values()))>2048:break
        u=canonical(edit(rows,r,changes))
        if decide(u,x,previous)!=(gold,truth):
            rejected.append('observed');continue
        try:proof=cover.require(rows,u)
        except Rejected as exc:
            rejected.append(str(exc));continue
        return u,dict(index=r,delta=changes,prior=observed,candidate=[gold,truth],
            ray=ray,steps=k,rejected=rejected,proof=proof)
    raise Rejected('infeasible')
