"""Persistent paired editing and exact edge-deletion evidence.
Input edges use uppercase codes, both orientations refer to one underlying fact.
"""
from film_probe import *
from types import MappingProxyType as frozen

def canonical(x,r,y):
    return (x,r,y) if r.isupper() else (y,r.upper(),x)

def facts(g):
    for x in range(len(g)):
        for r,targets in g[x].items():
            if r.isupper():
                for y in sorted(targets):yield x,r,y

class Version:
    __slots__=('previous','changes','size','touched','writes')
    def __init__(self,previous,changes,size,touched=(),writes=0):
        object.__setattr__(self,'previous',previous)
        object.__setattr__(self,'changes',frozen({i:frozen({r:frozenset(v) for r,v in d.items() if v})
                                                 for i,d in changes.items()}))
        object.__setattr__(self,'size',size)
        object.__setattr__(self,'touched',frozenset(touched))
        object.__setattr__(self,'writes',writes)
    def __setattr__(self,k,v):
        raise TypeError('immutable')
    @classmethod
    def image(cls,g):
        for i,d in enumerate(g):
            for r,targets in d.items():
                for y in targets:check(i in g[y].get(r.swapcase(),()),'inverse absent')
        return cls(None,dict(enumerate(g)),len(g))
    def __len__(self):return self.size
    def __getitem__(self,i):
        if not isinstance(i,int) or not 0<=i<self.size:raise IndexError
        state=self
        while i not in state.changes:state=state.previous
        return state.changes[i]
    def rollback(self):
        check(self.previous is not None,'base image')
        return self.previous
    def edit(self,remove=(),add=()):
        minus=set(remove);plus=set(add)
        check(not (minus&plus),'same fact both removed and added')
        changed={};dirty=set()
        for flag,edges in [(False,minus),(True,plus)]:
            for x,r,y in edges:
                check(r in REL.values() and type(x)==int and type(y)==int and
                      0<=x<self.size and 0<=y<self.size,'malformed edge')
                for source,code,target in [(x,r,y),(y,r.lower(),x)]:
                    row=changed.setdefault(source,dict(self[source]))
                    if (source,code) not in dirty:
                        row[code]=set(row.get(code,()))
                        dirty.add((source,code))
                    bucket=row[code]
                    check((target in bucket)!=flag,'stale transaction')
                    if flag:bucket.add(target)
                    else:bucket.remove(target)
        return Version(self,changed,self.size,dirty,len(minus)+len(plus))

def deletion_map(g,starts,words):
    """At each endpoint maintain the intersection of path-edge supports.
    A physical fact is responsible iff deleting it blocks every realizing path.
    """
    touched=set();traversed=set();deltas=defaultdict(int);pairs=set()
    for q,s in enumerate(starts):
        for j,word in enumerate(words):
            prev={s:frozenset()}
            for r in word:
                nxt={};incoming=defaultdict(set)
                for a,cut in prev.items():
                    touched.add((a,r))
                    for y in g[a].get(r,()):
                        edge=canonical(a,r,y);traversed.add(edge)
                        if y==s:continue
                        incoming[y].add(edge)
                        val=cut|{edge}
                        nxt[y]=nxt[y]&val if y in nxt else val
                prev=nxt
            bit=1<<(q*len(words)+j)
            for y,cut in prev.items():
                for e in cut:deltas[e]|=bit
                if len(incoming[y])==2:pairs.add(tuple(sorted(incoming[y])))
    return touched,traversed,deltas,pairs

def probes(g,roots,words):
    compiled=plan(words)
    return [v for s in roots for v in multi(g,s,compiled)]

def disagreements(left,right):
    return sum(1<<j for j,(a,b) in enumerate(zip(left,right,strict=True)) if a!=b)

def affected(g,h,words):
    """Exact changed signals by backward candidates from each edited row.
    First changed transition implies an old prefix reaches that row.
    Reverse preimage may include spurious candidates; replay both to decide.
    """
    dirty=defaultdict(set)
    for x,r in h.touched:dirty[r].add(x)
    out=[]
    for i,w in enumerate(words):
        starts=set()
        for t,r in enumerate(w):
            if r not in dirty:continue
            now=dirty[r]
            for p in reversed(w[:t]):
                now={v for u in now for v in g[u].get(p.swapcase(),())}
            starts.update(now)
        for root in starts:
            if read(g,root,w)!=read(h,root,w):out.append((root,i))
    return out

def switch(g,touched):
    """A two-edge switch leaving every probed directed row unchanged."""
    seen=defaultdict(list)
    for x,r,y in facts(g):
        if r not in 'ADW' or (x,r) in touched or (y,r.lower()) in touched:continue
        for a,b in seen[r]:
            if len({a,b,x,y})!=4:continue
            if b in g[x][r] or y in g[a][r]:continue
            return {(a,r,b),(x,r,y)},{(a,r,y),(x,r,b)}
        seen[r].append((x,y))
    raise ValueError('no witness')

def payload(g,h):
    """Read-equivalent range and sorted membership representation on a
    fixed node universe. Only valid for edits preserving every row length."""
    q=1<<24
    header={};targets=[0]
    for x in range(len(g)):
        for r,y in sorted(g[x].items()):
            first=len(targets)
            check(0<first<q and 0<len(y)<q,'word size')
            header[x,r]=first*q+len(y)
            targets.extend(v+1 for v in sorted(y))
    delta={}
    for x,r in h.touched:
        cursor,length=divmod(header[x,r],q)
        new=sorted(h[x][r])
        check(length==len(new),'would require repacking')
        for j,v in enumerate(new,cursor):
            if targets[j]!=v+1:delta[j]=v+1
    def compare(image,changes):
        for x in range(len(image)):
            for r,neighbors in image[x].items():
                cursor,length=divmod(header[x,r],q)
                check(tuple(changes.get(j,targets[j])-1 for j in range(cursor,cursor+length))==
                      tuple(sorted(neighbors)),'ordered row mismatch')
    compare(h,delta);compare(h.rollback(),{})
    return dict(ranges=len(header),memberships=len(targets)-1,
                changed_range_headers=0,changed_memberships=len(delta),
                all_ranges_replayed_both_versions=True)

def audit(g,roots,words,scope=True):
    version=Version.image(g)
    initial=probes(version,roots,words)
    touched,seen,impact,pairs=deletion_map(version,roots,words)
    allfacts=set(facts(version))
    check(set(impact)<=seen<=allfacts,'deletion support')
    for e in sorted(seen):
        alt=version.edit([e])
        change=disagreements(initial,probes(alt,roots,words))
        check(change==impact.get(e,0) and alt.rollback() is version,'single deletion replay')
    tandem=0
    for e,f in sorted(pairs):
        if e in impact or f in impact:continue
        alt=version.edit([e,f])
        tandem=disagreements(initial,probes(alt,roots,words)).bit_count()
        if tandem:break
    remove,add=switch(version,touched)
    alt=version.edit(remove,add)
    check(not (alt.touched&touched) and probes(alt,roots,words)==initial,'hidden switch')
    check(all(len(alt[x][r])==len(version[x][r]) for x,r in alt.touched),'same lengths')
    signals=affected(version,alt,words)
    if scope:
        expected=changed_by(signals);plan_cache=plan(words)
        for i in range(len(g)):
            a=multi(version,i,plan_cache)
            z=multi(alt,i,plan_cache)
            check({j for j,(v,w) in enumerate(zip(a,z)) if v!=w}==
                  expected.get(i,set()),'candidate completeness')
    for x,r,y in remove|add:
        check((y in alt[x].get(r,()))==(x in alt[y].get(r.lower(),()))==((x,r,y) in add),
              'paired update')
    changed={x for x,w in signals}
    check(not (set(roots)&changed),'witness contradicts probes')
    reverse=alt.edit(add,remove)
    check(set(facts(reverse))==allfacts and alt.rollback() is version and
          probes(alt.rollback(),roots,words)==initial,'reverse edit or rollback')
    return dict(packed=payload(version,alt),touched_rows=len(touched),traversed=len(seen),detected=len(impact),
       invisible=len(allfacts)-len(impact),untraversed=len(allfacts)-len(seen),
       traversed_invisible=len(seen)-len(impact),all_traversed_replayed=True,
       single_effects=sum(m.bit_count() for m in impact.values()),joint_only_changed=tandem,
       switch=dict(remove=2,add=2,changed_directional_rows=len(alt.touched),
                   changed_roots=len(changed),changed_signals=len(signals),probe_changes=0,
                   direct_signals=sum(len(words[j])==1 for x,j in signals),
                   changed_programs=len({j for x,j in signals}),full_replay=scope,
                   rollback=True,inverse_transaction=True))

def changed_by(changes):
    out=defaultdict(set)
    for x,j in changes:out[x].add(j)
    return out
