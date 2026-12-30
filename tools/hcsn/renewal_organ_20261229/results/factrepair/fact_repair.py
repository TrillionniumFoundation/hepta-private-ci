"""Sparse ordered-path incremental replay. No disk or service access.
The caller must supply a complete net delta between the two read snapshots.
Version identity, permissions and the trustworthiness of the reader are external.
"""
from operator import index
from types import MappingProxyType as freeze
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass


from collections.abc import Mapping
_DROP=object()

@dataclass(frozen=True,eq=False)
class _Layer(Mapping):
    """Read-only sparse overlay. The parent is not copied or modified."""
    base:object
    patch:object
    size:int

    def __getitem__(self,k):
        t=self
        while isinstance(t,_Layer):
            if k in t.patch:
                v=t.patch[k]
                if v is _DROP:raise KeyError(k)
                return v
            t=t.base
        return t[k]

    def __len__(self):return self.size

    def __iter__(self):
        t=self;seen=set()
        while isinstance(t,_Layer):
            for k,v in t.patch.items():
                if k in seen:continue
                seen.add(k)
                if v is not _DROP:yield k
            t=t.base
        for k in t:
            if k not in seen:yield k

def _layer(parent,patch):
    if not patch:return parent
    n=len(parent)
    for k,v in patch.items():n+=int(v is not _DROP)-int(k in parent)
    return _Layer(parent,freeze(patch.copy()),n)

Q=1<<24
LIMIT=Q*Q

def check(ok,why):
    if not ok:raise ValueError(why)

def number(v):
    check(not isinstance(v,bool),'bool is not an identifier')
    return index(v)

def state(x):
    x=number(x)
    check(0<=x<LIMIT,'state out of 48-bit range')
    return x

def rel(p):
    if type(p) is str:
        check(bool(p),'empty relation')
        return p
    return number(p)

def key(k):
    p,x=k
    return rel(p),state(x)

def result(y):return None if y is None else state(y)

def decode_page(p,b,page):
    """Page format (10-bit mask, ten low coefficients, ten high coefficients)."""
    mask,lo,hi=page
    mask=number(mask);lo=list(map(number,lo));hi=list(map(number,hi))
    check(0<=mask<1024 and len(lo)==len(hi)==10,'page shape')
    entries={}
    for i,(a,c) in enumerate(zip(lo,hi)):
        check(0<=a<Q and 0<=c<Q,'coefficient')
        x=10*b+i
        if x>=LIMIT:check(not mask>>i&1,'tail page')
        elif mask>>i&1:entries[p,x]=a+Q*c
        else:entries[p,x]=None
    return entries

def _positions(trace):
    d=defaultdict(list)
    for t,(p,x,y) in enumerate(trace):d[p,x].append(t)
    return {k:tuple(q) for k,q in d.items()}

def _finish(x,trace):
    return x if not trace else trace[-1][-1]

@dataclass(frozen=True)
class Paths:
    """Persistent snapshots. Reuse the parent object directly for an O(1) rollback.
    All dicts stored by the factory are read-only; values in traces are immutable.
    """
    queries:object
    traces:object
    watch:object
    known:object
    stats:object

    @classmethod
    def capture(cls,queries,read,*,known=None,read_page=None):
        """queries={id:(start,(relation,...))}; read(P,x) returns int or None.
        Optional read_page(P,block) replaces single-key reads and reveals all slots.
        """
        qs={i:(state(x),tuple(map(rel,rs))) for i,(x,rs) in queries.items()}
        memo={key(k):result(v) for k,v in (known or {}).items()}
        return cls(freeze(qs),freeze({}),freeze({}),freeze(memo),None)._build(
            {},read,False,read_page,initial=True)[0]

    def answer(self,qid):
        return _finish(self.queries[qid][0],self.traces[qid])

    def trace(self,qid):return self.traces[qid]

    def compact(self):
        """Optional explicit flattening for a long-lived chain. O(size) materialization."""
        return type(self)(self.queries,freeze(dict(self.traces)),
                  freeze({k:freeze(dict(v)) for k,v in self.watch.items()}),
                  freeze(dict(self.known)),self.stats)

    def touched(self,keys):
        return frozenset(qid for k in keys for qid in self.watch.get(key(k),()))

    def repair(self,after,read,verify=False,*,read_page=None):
        """after={(P,x):new_int_or_None,...}. None explicitly deletes.
        A complete change list is mandatory, including insertions into old holes.
        With verify=True, re-read every required changed key. It does not audit
        omitted changes or deliberate no-op rewrites. Exceptions leave parent intact.
        """
        changes={key(k):result(v) for k,v in after.items()}
        return self._build(changes,read,verify,read_page,initial=False)

    def _build(self,changes,read,verify,read_page,initial):
        # A key with a known unchanged value is a semantic no-op.
        net={k:v for k,v in changes.items() if k not in self.known or self.known[k]!=v}
        marks=defaultdict(list)
        if initial:
            for i in self.queries: marks[i]=[]
        else:
            for k in net:
                for i,slots in self.watch.get(k,{}).items():marks[i].extend(slots)
        memo={k:(_DROP if verify else v) for k,v in net.items()}
        def cached(k):
            if k in memo:return memo[k]
            return self.known.get(k,_DROP)
        queried=set()
        missing=set()
        def lookup(k):
            if (k in net and verify) or (k not in net and k not in self.known):missing.add(k)
            value=cached(k)
            if value is not _DROP:return value
            p,x=k
            if read_page is None:
                check(callable(read),'single-key reader required')
                _values={k:result(read(p,x))}
                queried.add(k)
            else:
                b=x//10
                _values=decode_page(p,b,read_page(p,b))
                queried.add((p,b))
            for e,v in _values.items():
                oldval=cached(e)
                check(oldval is _DROP or oldval==v,'inconsistent page or snapshot')
                check(e not in net or net[e]==v,'delta disagrees with reader')
                memo[e]=v
            return memo[k]

        traces={};watch={}
        patched=defaultdict(dict)
        damage=reused=cuts=extensions=answers=0
        before_rows=after_rows=bound=0
        for i,points in marks.items():
            old=self.traces.get(i,())
            start,rs=self.queries[i]
            if not initial:
                points.sort()
                t=points[0]
                x=old[t][1]
                new=list(old[:t])
                reused+=t
                bound+=len(rs)-t
            else:
                x=start;t=0;new=[];bound+=len(rs)
            while t<len(rs):
                # Match the state at this exact position before reusing any
                # old suffix or interior island. Stop at the next edited key.
                if t<len(old) and old[t][1]==x:
                    pos=bisect_left(points,t)
                    stop=points[pos] if pos<len(points) else len(old)
                    if stop>t:
                        new.extend(old[t:stop]);reused+=stop-t;t=stop
                        x=old[t-1][2]
                        if x is None:break
                        continue
                p=rs[t]
                y=lookup((p,x))
                new.append((p,x,y));damage+=1;t+=1
                if y is None:break
                x=y
            new=tuple(new)
            check(initial or old!=new,'spurious invalidation')
            traces[i]=new
            before_rows+=len(old);after_rows+=len(new)
            cuts+=max(0,len(old)-len(new))
            extensions+=max(0,len(new)-len(old))
            answers+=int(not initial and _finish(start,old)!=_finish(start,new))
            oldpos=_positions(old);newpos=_positions(new)
            for k in oldpos.keys()|newpos.keys():
                if oldpos.get(k)!=newpos.get(k):patched[k][i]=newpos.get(k)
        for k,updates in patched.items():
            dst=_layer(self.watch.get(k,freeze({})),
                       {i:(_DROP if v is None else v) for i,v in updates.items()})
            watch[k]=dst if dst else _DROP
        check(damage+reused==after_rows and damage<=bound,'position bookkeeping')
        check(len(queried)==(len(missing) if read_page is None else
              len({(p,x//10) for p,x in missing})),'oracle accounting')
        info=dict(queries=len(self.queries),affected=len(marks),answer_changes=answers,
                  known_nontrivial_or_new=len(net),semantic_positions_written=damage,
                  copied_positions=reused,removed_tail_positions=cuts,
                  extended_positions=extensions,old_affected_rows=before_rows,
                  new_affected_rows=after_rows,recompute_bound=bound,
                  changed_keys_required=len(missing&net.keys()),uncached_keys_required=len(missing),
                  reader_calls=len(queried),unit='page' if read_page else 'key',
                  postings_changed=len(patched),initial=initial)
        child=type(self)(self.queries,_layer(self.traces,traces),_layer(self.watch,watch),
                         _layer(self.known,memo),freeze(info.copy()))
        return child,info
