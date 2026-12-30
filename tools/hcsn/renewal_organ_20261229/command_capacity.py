"""Exact integer bias capacity, independent of array libraries and prior scripts.
For the frozen-group problem, pass immutable score vectors including initial bias.
Never consult unconfirmed labels. No file access in this module.
"""
from operator import index
from heapq import heappop,heappush

def _check(ok,why):
    if not ok:raise ValueError(why)

def _int(x):
    _check(not isinstance(x,bool),'integer required')
    return index(x)

def _row(sample,m,S):
    scores,j=sample
    j=_int(j); s=tuple(map(_int,scores))
    _check(0<=j<m and len(s)==m,'sample shape or class')
    return j,tuple(-((s[j]-s[i]-int(i<j))//S) for i in range(m))

def _base(b,Q,R):
    lo=[max(-Q-x,-R) for x in b]+[0]
    hi=[min(Q-x,R) for x in b]+[0]
    return tuple(tuple(0 if i==j else y-x for j,y in enumerate(lo)) for i,x in enumerate(hi))

def _can(F,r):
    j,w=r
    return all(x+y<=0 for x,y in zip(F[j],w))

def _append(F,r):
    j,w=r
    if not _can(F,r):return None
    col=[max(x+y for x,y in zip(row,w)) for row in F]
    return tuple(tuple(max(v,t+h) for v,h in zip(row,F[j])) for t,row in zip(col,F))

def _merged(F,items):
    """Force all immutable samples. Merge equal targets before closure."""
    caps={}
    for j,w in items:
        if j not in caps:caps[j]=w
        else:caps[j]=tuple(map(max,caps[j],w))
    for j,w in caps.items():
        F=_append(F,(j,w))
        if F is None: return None
    return F

def _least(F,b):
    m=len(b)
    cols=[max(row[j] for row in F[:m]) for j in range(m+1)]
    radius=max(0,max(F[m]),cols[m],(max(cols[:m])+1)//2)
    d=tuple(max(x,y-radius) for x,y in zip(F[m],cols))
    _check(d[-1]==0 and max(map(abs,d))==radius and
           all(d[i]+x<=d[j] for i,row in enumerate(F) for j,x in enumerate(row)),'least witness')
    return [u+v for u,v in zip(b,d)],radius

def _bits(mask):
    while mask:
        h=mask&-mask
        yield h.bit_length()-1
        mask-=h

class _Problem:
    def __init__(self,bias,protected,candidates,Q,S,radius):
        self.b=tuple(map(_int,bias))
        self.m=m=len(self.b)
        self.Q=Q=_int(Q);S=_int(S)
        _check(1<=m<=10 and 0<Q<=2**31 and 0<S<=2**24 and max(map(abs,self.b))<=Q,'domain')
        R=2*Q if radius is None else _int(radius)
        _check(0<=R<=2*Q,'invalid radius cap')
        self.P=[_row(q,m,S) for q in protected]
        self.C=[_row(q,m,S) for q in candidates]
        self.F=_merged(_base(self.b,Q,R),self.P)
        _check(self.F is not None,'infeasible protection or radius')
        self.ind=[i for i,c in enumerate(self.C) if _can(self.F,c)]
        self.mask=sum(1<<i for i in self.ind)
        self.arcs=[]
        for j in sorted({self.C[r][0] for r in self.ind}):
            ids=[r for r in self.ind if self.C[r][0]==j]
            for i in range(m):
                groups={}
                for r in ids:
                    w=self.C[r][1][i]
                    if w>self.F[i][j]:
                        groups[w]=groups.get(w,0)|(1<<r)
                if groups:self.arcs.append((i,j,sorted(groups.items(),reverse=True)))
        self.best=-1
        self.witness=None
        self.calls=0
        self.max_cycle=0

    def obstruction(self,mask):
        """Find a simple positive cycle and groups realizing its optional edges.
        Return () if the full mask is feasible.
        """
        self.calls+=1
        n=self.m+1
        A=[list(row) for row in self.F]
        bundles={}
        for i,j,groups in self.arcs:
            for w,support in groups:
                hit=mask&support
                if hit:
                    A[i][j]=w
                    bundles[i,j]=hit
                    break
        if not bundles:return ()
        # Synchronous max-plus relaxation with 0 at every node.
        # First improvement at step n => an improving n-edge walk.
        # Every contiguous cycle of that walk has strictly positive length.
        dist=[0]*n
        walks=[(j,) for j in range(n)]
        for _ in range(n):
            nextdist=dist.copy(); paths=walks.copy()
            last=None
            for i,row in enumerate(A):
                z=dist[i]
                for j,w in enumerate(row):
                    if z+w>nextdist[j]:
                        nextdist[j]=z+w; paths[j]=walks[i]+(j,);last=j
            if last is None:return ()
            dist,walks=nextdist,paths
        path=walks[last]
        seen={}
        for t,j in enumerate(path):
            if j in seen:
                cycle=path[seen[j]:t+1]
                edges=list(zip(cycle,cycle[1:]))
                out=tuple(bundles[e] for e in edges if e in bundles)
                _check(out and sum(A[u][v] for u,v in edges)>0 and
                       sum(x.bit_count() for x in out)==sum(out).bit_count(),'positive cycle')
                self.max_cycle=max(self.max_cycle,len(out))
                return out
            seen[j]=t
        raise ArithmeticError('missing repeated vertex')

    def record(self,F):
        bias,radius=_least(F,self.b)
        d=[x-y for x,y in zip(bias,self.b)]
        def hit(r):
            j,w=r
            return all(x+y<=d[j] for x,y in zip(d,w))
        _check(all(hit(r) for r in self.P),'protection lost')
        ids=[i for i,c in enumerate(self.C) if hit(c)]
        if len(ids)>self.best or (len(ids)==self.best and
                (radius,bias)<(self.witness['radius'],self.witness['bias'])):
            self.best=len(ids)
            self.witness=dict(bias=bias,radius=radius,accepted=ids)

    def greedy(self,mask,ordered):
        F=_merged(self.F,(self.C[i] for i in _bits(mask)))
        _check(F is not None,'invalid residual')
        for i in ordered:
            if not (mask>>i)&1:
                G=_append(F,self.C[i])
                if G is not None:F=G
        self.record(F)

    def run(self,node_limit):
        budget=_int(node_limit)
        _check(budget>=0,'negative node limit')
        full=self.mask
        if len({self.C[i][0] for i in self.ind})<=1:
            self.greedy(full,())
            return self.finish(self.best,0)
        ordered=sorted(self.ind,key=lambda i:(max(self.C[i][1]),i))
        self.greedy(0,ordered)
        if self.best<full.bit_count():self.greedy(0,reversed(ordered))
        # Heap priority is an inherited, valid upper bound; a budget cut never
        # reports an unproved exact result. Nodes may overlap.
        todo=[(-full.bit_count(),0,full)]
        seen={full}; explored=0; stamp=0
        while todo and explored<budget and -todo[0][0]>self.best:
            inherited,_,mask=heappop(todo)
            explored+=1
            remain=mask; penalty=0; splits=None
            while True:
                parts=self.obstruction(remain)
                if not parts:break
                if splits is None:splits=parts
                penalty+=min(x.bit_count() for x in parts)
                for x in parts:remain^=x
                if mask.bit_count()-penalty<=self.best:break
            upper=min(-inherited,mask.bit_count()-penalty)
            if upper<=self.best:continue
            self.greedy(remain,ordered)
            if not splits or upper<=self.best:continue
            for x in sorted(splits,key=int.bit_count):
                child=mask^x
                ub=min(upper,child.bit_count())
                if ub<=self.best or child in seen:continue
                stamp+=1
                seen.add(child); heappush(todo,(-ub,stamp,child))
        return self.finish(max(self.best,-todo[0][0] if todo else 0),explored)

    def finish(self,upper,nodes):
        return dict(self.witness,lower=self.best,upper=upper,optimal=self.best==upper,
                    individual=len(self.ind),individual_ids=self.ind,nodes=nodes,
                    cycle_calls=self.calls,max_cycle_targets=self.max_cycle)

def solve(bias,protected,candidates,Q=2**31,S=2**24,node_limit=10000,radius=None):
    """Return a feasible maximum-cardinality candidate set, or a certified interval.
    Each sample is (scores, target), using the original bias and lower-index tie winner.
    Protection records are mandatory. Candidate indices count duplicates separately.
    The reported radius is minimal for the returned accepted set, not necessarily
    minimal among all maximum-cardinality sets. Optional radius caps every coordinate.
    With <=1 target among individually admissible candidates, no branching is needed.
    """
    return _Problem(bias,protected,candidates,Q,S,radius).run(node_limit)
