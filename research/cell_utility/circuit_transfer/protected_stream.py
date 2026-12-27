"""Local, causal updates of a fixed protected kernel head. No network or payment operations."""
from itertools import permutations
from pathlib import Path
from time import perf_counter_ns as clock
import json
import sys
import numpy as np
import compile_edit as ce

p,m = ce.p,ce.m
BITS = (1,2,4)  # S,Q,M respectively
MODES = ("schur","solve","bp")


def require(flag):
    if not flag:
        raise ValueError("invalid stream or numerical invariant")


def magnitude(x):
    return float(np.max(abs(x),initial=0.))


def extend(mat,v):
    return np.concatenate((mat,v[None]),axis=0)


def border(mat,v,r):
    n = len(v)
    y = np.empty((n+1,n+1))
    y[:n,:n],y[n,:n],y[:n,n],y[n,n] = mat,v,v,r
    return y


class Student:
    """Host supplies only one authorized row on admission, and (owner,key) on removal."""
    def __init__(self,parent,cache,mode):
        require(mode in MODES)
        self.parent = parent
        self.w,self.root = cache
        self.mode = mode
        self.keys,self.owners,self.labels = [],{},{}
        self.raw = np.empty((0,parent.shape[0]))
        self.u = self.raw.copy()
        self.h = np.empty((0,len(self.w)))
        self.a = self.h.copy()
        self.d = np.empty((0,parent.shape[1]))
        self.c = self.d.copy()
        self.g = np.empty((0,0))
        self.inv = np.empty((0,0))
        self.model = (parent,(self.u,self.c))
        self.min_pivot = 1e300
        self.edits = 0

    def _added_coefficient(self,k,d,pivot):
        return (d-k@self.c)/pivot

    def _removed_coefficient(self,mask,j,b,r):
        return self.c[mask]-np.outer(b,self.c[j])/r

    def add(self,bit,key,x,label):
        require(type(bit) is int and bit in BITS and type(key) is int and key>=0)
        require(type(label) is int and 0<=label<self.parent.shape[1])
        x = np.asarray(x,dtype=float)
        require(x.shape==(self.parent.shape[0],) and np.isfinite(x).all() and x[-1]==1)
        n = len(self.keys)
        if key in self.owners:
            require(not self.owners[key]&bit)
            require(self.labels[key]==label and np.array_equal(self.raw[self.keys.index(key)],x))
            self.owners[key] |= bit
            return False
        norm = np.linalg.norm(x)
        require(np.isfinite(norm) and norm>0)
        u = x/norm
        h = (self.w@u)**2
        a = (h@self.root)@self.root.T
        k = (self.u@u)**2-(self.a@h+self.h@a)/2
        diag = float((u@u)**2-a@h)
        d = -(x@self.parent)
        d[label] += 1
        gram = border(self.g,k,diag)
        target = extend(self.d,d)
        if self.mode=="schur":
            t = self.inv@k
            pivot = float(1+diag-k@t)
            require(pivot>=1-1e-8)
            v = self._added_coefficient(k,d,pivot)
            c = extend(self.c-np.outer(t,v),v)
            self.inv = border(self.inv+np.outer(t,t)/pivot,-t/pivot,1/pivot)
            self.min_pivot = min(pivot,self.min_pivot)
        else:
            c = p.fit(gram,target,self.mode)
        self.raw,self.u = extend(self.raw,x),extend(self.u,u)
        self.h,self.a = extend(self.h,h),extend(self.a,a)
        self.d,self.g,self.c = target,gram,c
        self.keys.append(key)
        self.owners[key],self.labels[key] = bit,label
        self.compile()
        return True

    def remove(self,bit,key):
        require(type(bit) is int and bit in BITS and type(key) is int)
        require(key in self.owners and self.owners[key]&bit)
        rest = self.owners[key]^bit
        if rest:
            self.owners[key] = rest
            return False
        j = self.keys.index(key)
        mask = np.arange(len(self.keys))!=j
        gram = self.g[mask][:,mask].copy()
        target = self.d[mask]
        if self.mode=="schur":
            b,r = self.inv[mask,j],float(self.inv[j,j])
            require(r>0)
            c = self._removed_coefficient(mask,j,b,r)
            self.inv = self.inv[mask][:,mask]-np.outer(b,b)/r
        else:
            c = p.fit(gram,target,self.mode) if len(gram) else target.copy()
        self.raw,self.u = self.raw[mask],self.u[mask]
        self.h,self.a = self.h[mask],self.a[mask]
        self.d,self.g,self.c = target,gram,c
        del self.keys[j],self.owners[key],self.labels[key]
        self.compile()
        return True

    def compile(self):
        self.edits += 1
        if not self.keys:
            self.model = (self.parent,(self.u,self.c))
            return
        self.model = (self.parent,(np.vstack((self.u,self.w)),np.vstack((self.c,-self.a.T@self.c))))

    def dynamic_bytes(self):
        items = (self.raw,self.u,self.h,self.a,self.d,self.g,self.c,self.inv,*self.model[1])
        return sum(v.nbytes for v in {id(t):t for t in items}.values())


def setup(base,supp,more):
    data = p.r.t.inputs(base,supp)
    feat,masks,_,labels,_ = p.r.panel(data)
    _,_,old,prior,tests = p.setup(base,supp,more)
    teachers = {b:np.flatnonzero(masks[j,1]).tolist() for b,j in zip(BITS,(1,2,0))}
    require(list(map(len,teachers.values()))==[20,71,39])
    require(len(set().union(*teachers.values()))==114)
    return feat["e"],labels,old,prior,tests,teachers


def events(teachers,join,leave):
    for add,order in ((True,join),(False,leave)):
        for b in order:
            rows = teachers[b] if add else teachers[b][::-1]
            for i,key in enumerate(rows):
                yield add,b,key,i==len(rows)-1


def apply(head,event,x,y):
    add,b,key,_ = event
    return head.add(b,key,x[key],int(y[key])) if add else head.remove(b,key)


def terminal(head):
    require(not head.keys and not head.owners and not head.labels)
    require(head.edits==228 and head.dynamic_bytes()==0)



def examine(x,y,old,prior,tests,teachers,cache):
    q = np.vstack([old]+[a[0] for a in tests.values()])
    parent = 2*prior
    protected = old@parent
    original = m.top(protected)
    targets = np.eye(parent.shape[1])[y]-x@parent
    # Independent batch construction for every complete coalition.
    refs = {0:q@parent}
    for i in range(1,8):
        sel = sorted(set().union(*(teachers[b] for b in BITS if b&i)))
        model = ce.build(x[sel],y[sel],prior,cache,"factor","solve")
        refs[i] = ce.scores(q,model,"factor")
    expected = {i:m.top(v) for i,v in refs.items()}
    encoded = {str(i):acts[len(old):].tolist() for i,acts in expected.items()}
    pin = json.loads((m.HOME/"protected_value.json").read_bytes())
    require(m.digest(encoded)==pin["digest"])
    worst = dict(inverse=0.,normal=0.,coefficient=0.,score=0.,anchor=0.)
    counts = dict(events=0,boundaries=0,edits=0,paths=0)
    pivot,peak = 1e300,0
    for join in permutations(BITS):
        for leave in permutations(BITS):
            s = Student(parent,cache,"schur")
            live = {}
            coalition = 0
            for e in events(teachers,join,leave):
                add,b,key,last = e
                before = s.model
                edit = apply(s,e,x,y)
                if add:
                    live.setdefault(key,set()).add(b)
                else:
                    live[key].remove(b)
                    if not live[key]:
                        del live[key]
                require(s.owners=={k:sum(t) for k,t in live.items()})
                require(len(s.keys)==len(live) and set(s.keys)==set(live)==set(s.labels))
                require(all(s.labels[k]==y[k] for k in live))
                require(edit==(s.model is not before))
                counts["events"] += 1
                counts["edits"] += int(edit)
                peak = max(peak,s.dynamic_bytes())
                if s.keys:
                    u = p.unit(x[s.keys])
                    h = (u@cache[0].T)**2
                    t = h@cache[1]
                    gram = (u@u.T)**2-t@t.T+np.eye(len(u))
                    rhs = targets[s.keys]
                    worst["inverse"] = max(worst["inverse"],magnitude(gram@s.inv-np.eye(len(u))))
                    worst["normal"] = max(worst["normal"],magnitude(gram@s.c-rhs))
                    worst["coefficient"] = max(worst["coefficient"],magnitude(np.linalg.solve(gram,rhs)-s.c))
                else:
                    require(s.dynamic_bytes()==0)
                if last:
                    coalition ^= b
                    score = ce.scores(q,s.model,"factor")
                    counts["boundaries"] += 1
                    worst["score"] = max(worst["score"],magnitude(score-refs[coalition]))
                    worst["anchor"] = max(worst["anchor"],magnitude(score[:len(old)]-protected))
                    require(np.array_equal(m.top(score),expected[coalition]))
                    require(np.array_equal(m.top(score[:len(old)]),original))
            terminal(s)
            pivot = min(pivot,s.min_pivot)
            counts["paths"] += 1
    require(max(worst.values())<1e-8)
    return dict(counts=counts,max_error=worst,min_pivot=pivot,peak_dynamic_array_bytes=peak,
                anchor_rows=len(old),test_rows=len(q)-len(old),reference=m.digest(encoded))


def measure(x,y,old,prior,tests,teachers):
    path = list(events(teachers,BITS,BITS))
    parent = 2*prior
    cache_ns = []
    result = {k:[] for k in MODES}
    for rep in range(-2,10):
        start = clock()
        cache = ce.cache(old)
        if rep>=0:
            cache_ns.append(clock()-start)
        for method in MODES if rep%2==0 else MODES[::-1]:
            total = clock()
            s = Student(parent,cache,method)
            elapsed = []
            for e in path:
                t = clock()
                changed = apply(s,e,x,y)
                end = clock()
                if changed:
                    elapsed.append(end-t)
            stop = clock()
            terminal(s)
            require(len(elapsed)==228)
            if rep>=0:
                result[method].append([stop-total,*np.percentile(elapsed,[50,95]).tolist(),max(elapsed)])
    return dict(cache_ns=cache_ns,times_ns=result,median_cache_ns=float(np.median(cache_ns)),
                medians_ns={k:np.median(v,axis=0).tolist() for k,v in result.items()})


def report(*paths):
    items = setup(*paths)
    c = ce.cache(items[2])
    return dict(checks=examine(*items,c),timing=measure(*items),
                fixed_array_bytes=sum(v.nbytes for v in c)+items[3].nbytes,
                online_encoder=False,network=False,production=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
