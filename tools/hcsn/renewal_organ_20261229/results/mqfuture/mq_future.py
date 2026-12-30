"""Exact look-ahead guards for deterministic edits and unknown queries.
Only immutable common keys outside mutable are omitted from the case maps.
"""
from collections import defaultdict
from functools import lru_cache
import mq_branch as b

class Envelope:
    def __init__(self,prior,committed,edits):
        self.D=prior
        self.E={k:v for k,v in committed.items() if prior.get(k)!=v}
        self.edits=edits
        self.full=(1<<len(edits))-1
        self.owners=defaultdict(int);self.out=defaultdict(set)
        for i,row in enumerate(edits):
            for k,v in row.items():
                b.check(k in committed and committed[k]==v,'not a subset of committed')
                if k in self.E:self.owners[k]|=1<<i
        for x,r in set(prior)|set(committed):self.out[x].add(r)
    def requirements(self,i,s,h=4):
        """All guarded mutable slots and reachable subjects before steps 1..h."""
        b.check(h>=1 and s is not None,'reachability domain')
        edits=self.edits[i]
        live={s};visited=set();required={}
        for _ in range(h):
            following=set()
            for x in live:
                for r in self.out.get(x,()):
                    k=x,r
                    target=edits.get(k,self.D.get(k))
                    if k in self.E:required[k]=target
                    if target is not None:following.add(target)
            visited.update(live)
            live=following-visited
            if not live:break
        return required,visited
    def path_adaptation(self,i,s,h,base,shadow):
        """Compare a child fork fixed before a question with adapting to one
        known sequence after it is given. Counts distinct slots, not visits.
        Requires only self.E keys to be mutable in the source image.
        """
        need,_=self.requirements(i,s,h)
        repairs={k:v for k,v in need.items() if shadow.get(k,base.get(k))!=v}
        if len(repairs)<=1:return len(repairs),len(repairs)
        edited=self.edits[i]
        best=0
        def follow(x,j,diff):
            nonlocal best
            if j==0 or len(diff)+j<=best:return
            for r in self.out.get(x,()):
                k=x,r
                seen=diff|{k} if k in repairs else diff
                best=max(best,len(seen))
                if best==min(len(repairs),h):return
                target=edited.get(k,self.D.get(k))
                if target is not None:follow(target,j-1,seen)
        follow(s,h,set())
        return len(repairs),best
    def propagate(self,s,h):
        """Symbolic simultaneous BFS. Records cases requiring on/off at each slot."""
        b.check(s is not None and h>=1,'domain')
        active={s:self.full};past=defaultdict(int)
        pos=defaultdict(int);neg=defaultdict(int)
        for _ in range(h):
            nxt=defaultdict(int)
            for x,arrive in active.items():
                new=arrive&~past[x]
                if not new:continue
                past[x]|=new
                for r in self.out.get(x,()):
                    k=x,r
                    left=new
                    if k in self.E:
                        switched=new&self.owners.get(k,0)
                        left=new^switched
                        if switched:
                            pos[k]|=switched
                            dest=self.E[k]
                            if dest is not None:nxt[dest]|=switched
                        if left:neg[k]|=left
                    dest=self.D.get(k)
                    if left and dest is not None:nxt[dest]|=left
            active=nxt
        return pos,neg

def color_masks(colors):
    masks=defaultdict(int)
    for i,c in enumerate(colors):masks[c]|=1<<i
    return tuple(masks.values())

def split_signatures(full,positive):
    """Equal reached active-key sets are exactly the behavior classes."""
    parts=[full] if full else []
    for switches in positive.values():
        parts=[a for g in parts for a in (g&switches,g&~switches) if a]
    return parts

def bipartition(adj,mask):
    """Return one or two nonempty parts, or None if an odd cycle is found."""
    if not mask:return ()
    active=mask;left=right=0
    while active:
        work=active&-active
        which=0
        while work:
            if work&(right if not which else left):return None
            if which:left,right=left,right|work
            else:left|=work
            active&=~work
            following=0
            for i in b.bits(work):following|=adj[i]
            if following&(right if which else left):return None
            work=following&active;which=1-which
    return (left,right) if right else (left,)

class Common:
    """Exact branch count for one common future anchor given a valid old <=3-coloring."""
    def __init__(self,envelope,old,colors):
        self.env=envelope;self.old=old
        b.check(len(old)==len(colors)==len(envelope.edits),'length')
        b.merge_groups(old,colors)
        self.classes=color_masks(colors)
        b.check(len(self.classes)<=3,'need a known old 3-coloring')
        self.adj=b.graph(old)[0]
        self.nonempty=sum(1<<i for i,q in enumerate(self.adj) if q)
        self.off=defaultdict(int)
        for i,row in enumerate(old):
            for k,v in row.items():
                local=envelope.edits[i].get(k,envelope.D.get(k))
                b.check(v==local,'old case is not locally valid')
                if k in envelope.E and v!=envelope.E[k]:self.off[k]|=1<<i
            b.check(all(row.get(k,object())==v for k,v in envelope.edits[i].items()),'writes required')
    @lru_cache(maxsize=8192)
    def exact(self,mask):
        if not mask:return ()
        if not mask&(mask-1):return (mask,)
        # If the restriction already uses all three colors and has an odd
        # cycle, three are necessary. Preserve that coloring as a witness.
        parts=bipartition(self.adj,mask&self.nonempty)
        if parts is None:return tuple(x&mask for x in self.classes if x&mask)
        if len(parts)<2:return (mask,)
        return (parts[0]|(mask&~self.nonempty),parts[1])
    @lru_cache(maxsize=1024)
    def improve(self,group,sub):
        """When a lower bound is missed, try all recolorings of one
        excess-use key's consumers. Keep only verified improvements."""
        from itertools import product
        old=self.exact(group)
        def measure(arr):
            return sum(sum(bool(c&seen) for c in arr) for seen in sub)
        floor=sum(len(self.exact(seen)) for seen in sub)
        best_cost=measure(old);best=old
        for seen in sub:
            if sum(bool(c&seen) for c in old)==len(self.exact(seen)):continue
            vertices=list(b.bits(seen))
            if len(vertices)>9:continue
            fixed=[m&~seen for m in old]
            choices=[[j for j,u in enumerate(fixed) if not self.adj[v]&u] for v in vertices]
            for orientation in product(*choices):
                fresh=fixed.copy()
                for i,c in zip(vertices,orientation):
                    if self.adj[i]&fresh[c]:break
                    fresh[c]|=1<<i
                else:
                    score=measure(fresh)
                    if score<best_cost:
                        best_cost=score;best=tuple(fresh)
                        if best_cost==floor:return best
        return best
    @lru_cache(maxsize=256)
    def tighten(self,group,sub):
        """Try to attain the sum of local minima. If that fails, add at most
        one to the bound, and only after every relevant quotient refuted k colors.
        This refinement is conditional on the minimum total number of branches.
        """
        from itertools import product
        import mq_branch_patch as patches
        current=self.improve(group,sub)
        k=len(current)
        floor=sum(len(self.exact(x)) for x in sub)
        price=sum(sum(bool(c&x) for c in current) for x in sub)
        if floor==price:return current,0
        fixed=[];split=[]
        for subset in set(sub):
            needed=len(self.exact(subset))
            if needed==k:continue
            if needed==1:fixed.append(subset);continue
            b.check(needed==2 and k==3,'palette assumption')
            remaining=subset;parts=[]
            while remaining:
                layer=remaining&-remaining;a=0;d=0;first=True
                while layer:
                    if first:a|=layer
                    else:d|=layer
                    remaining^=layer;next_layer=0
                    for i in b.bits(layer):next_layer|=self.adj[i]
                    layer=remaining&next_layer;first=not first
                parts.append((a,d))
            split.append(parts)
        nvars=sum(len(r)-1 for r in split)
        if nvars>10:return current,0
        live=list(b.bits(group))
        proven=True
        for vec in product((0,1),repeat=nvars):
            values=iter(vec);masks=fixed.copy()
            for parts in split:
                left,right=parts[0]
                for sides in parts[1:]:
                    orient=next(values)
                    left|=sides[orient];right|=sides[1-orient]
                masks.extend((left,right))
            unite=patches._unify(len(self.old),masks)
            try:merged=b.merge_groups((self.old[i] for i in live),(unite[i] for i in live))
            except ValueError:continue
            rows=list(merged.values())
            cert=b.solve(rows,node_limit=300)
            b.verify(rows,cert)
            if cert['upper']<=k:
                assignment=dict(zip(merged,cert['colors']))
                result=[0]*k
                for i in live:result[assignment[unite[i]]]|=1<<i
                b.check(all(result) and sum(sum(bool(c&x) for c in result) for x in sub)==floor,
                        'compact assignment')
                return tuple(result),0
            if cert['lower']<=k:proven=False
        return current,int(proven)
    def solve(self,start,h):
        on,off=self.env.propagate(start,h)
        for k,v in self.off.items():off[k]|=v
        parts=split_signatures(self.env.full,on)
        lower=cost=0;all_masks=[]
        for group in parts:
            local=self.exact(group)
            sub=tuple(sorted(v&group for v in off.values() if v&group and v&group!=group))
            if any(len(self.exact(v))<sum(bool(c&v) for c in local) for v in sub):
                local,surcharge=self.tighten(group,sub)
                lower+=surcharge
            all_masks.extend(local)
            for impacted in off.values():
                seen=group&impacted
                if not seen:continue
                if seen==group:lower+=len(local);cost+=len(local)
                else:
                    lower+=len(self.exact(seen))
                    cost+=sum(bool(c&seen) for c in local)
        b.check(sum(all_masks)==self.env.full and lower<=cost,'common cover')
        return dict(signatures=len(parts),branches=len(all_masks),entry_floor=lower,
                    entries=cost,assignment=all_masks)

def preserve_change(old_graph,new_graph,subjects):
    """Given complete old and new effective mappings and the old reachable
    subject set, return the smallest per-case compensating key/value map.
    Includes keys never in the old mutable vocabulary (negative evidence).
    """
    return {k:old_graph.get(k) for k in set(old_graph)|set(new_graph)
            if k[0] in subjects and old_graph.get(k)!=new_graph.get(k)}
