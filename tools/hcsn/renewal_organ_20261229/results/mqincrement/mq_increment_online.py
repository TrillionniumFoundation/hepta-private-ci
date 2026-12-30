"""Online storage guards for partially specified cases. No dataset access.
Every call returns a new immutable snapshot. Scalar keys are (subject,relation)
pairs, sentinels and identifiers must be immutable. None is a required miss.
"""
from dataclasses import dataclass
from types import MappingProxyType as frozen
import mq_branch as b

@dataclass(frozen=True)
class Branch:
    demands: object
    subjects: frozenset
    patch: object
    @staticmethod
    def of(base,row,subjects):
        row=dict(row)
        return Branch(frozen(row),frozenset(subjects),
                      frozen({k:v for k,v in row.items() if v!=base.get(k)}))
    def price(self,base,row,subjects):
        """Return the minimum extra entries on this fixed branch, or None."""
        extra=0
        for key,v in row.items():
            if key in self.demands:
                if self.demands[key]!=v:return None
            elif v!=base.get(key):
                if key[0] in self.subjects:return None
                extra+=1
        for key,v in self.patch.items():
            if key[0] in subjects and key not in row:return None
        return extra

@dataclass(frozen=True,eq=False)
class Snapshot:
    base: object
    branches: tuple
    route: object
    previous: object=None
    @classmethod
    def initial(cls,base,entries=(),colors=()):
        """Entries are (fresh id, sparse demand dictionary, protected subjects).
        On the latter, unspecified values mean effective base defaults, even
        absent keys. Starting colors must be contiguous from 0.
        """
        rows=list(entries);colors=list(colors)
        k=len(set(colors))
        b.check(set(colors)==set(range(k)),'starting branch names')
        empty=cls(frozen(dict(base)),tuple(Branch.of(base,{},()) for _ in range(k)),frozen({}))
        result,_=empty._append(rows,colors)
        return cls(result.base,result.branches,result.route)
    @property
    def cost(self):return sum(len(g.patch) for g in self.branches)
    def lookup(self,uid,key):
        return self.branches[self.route[uid]].patch.get(key,self.base.get(key))
    def _append(self,entries,forced=None):
        route=dict(self.route);branches=list(self.branches);spent=0
        for t,(uid,demand,protected) in enumerate(entries):
            b.check(uid not in route,'new context identifier required')
            row=dict(demand);subjects=frozenset(protected)
            selected=range(len(branches)) if forced is None else (forced[t],)
            candidates=[]
            for j in selected:
                n=branches[j].price(self.base,row,subjects)
                if n is not None:candidates.append((n,j))
            if not candidates:
                b.check(forced is None,'inconsistent forced assignment')
                j=len(branches);g=Branch.of(self.base,row,subjects);branches.append(g)
                spent+=len(g.patch)
            else:
                delta,j=min(candidates)
                old=branches[j];g=Branch.of(self.base,{**old.demands,**row},old.subjects|subjects)
                b.check(delta==len(g.patch)-len(old.patch),'local minimum')
                spent+=delta;branches[j]=g
            route[uid]=j
        if forced is not None:b.check(len(forced)==len(route)-len(self.route),'route length')
        result=Snapshot(self.base,tuple(branches),frozen(route),self)
        b.check(result.cost-self.cost==spent,'increment accounting')
        return result,spent
    def append(self,entries):
        """Exact one-step lexicographic choice. A batch runs in order."""
        return self._append(entries)
    def rebase(self,changes):
        """Materialize protected base defaults before replacing them. A None
        write is a deletion. Counts changed branch-key entries only.
        """
        delta={k:v for k,v in changes.items() if v!=self.base.get(k)}
        base=frozen({**self.base,**delta});updated=[];changed=0
        for g in self.branches:
            need=dict(g.demands)
            for key in delta:
                if key[0] in g.subjects:need.setdefault(key,self.base.get(key))
            new=Branch.of(base,need,g.subjects)
            changed+=sum((key in g.patch)!=(key in new.patch) for key in delta)
            updated.append(new)
        return Snapshot(base,tuple(updated),self.route,self),changed
    def rollback(self):
        b.check(self.previous is not None,'genesis version')
        return self.previous

    def anchored_rows(self,entries):
        """Compress old immovable branches into anchors for offline packing.
        The caller must keep distinct anchor colors. If all anchors conflict
        this is automatic. No fictitious private slots are billed.
        """
        requests=[(g.demands,g.subjects) for g in self.branches]
        requests.extend((dict(row),frozenset(S)) for uid,row,S in entries)
        deviations={}
        for row,S in requests:
            for key,value in row.items():
                if value!=self.base.get(key):deviations.setdefault(key[0],set()).add(key)
        out=[]
        for row,S in requests:
            demand=dict(row)
            for x in S:
                for key in deviations.get(x,()):demand.setdefault(key,self.base.get(key))
            out.append(demand)
        return out
    def append_colored(self,entries,colors):
        """Use a checked packing of anchors + all fresh contexts. Validate
        against the actual guards even when given a malicious packing."""
        entries=list(entries);colors=list(colors);m=len(self.branches)
        b.check(len(colors)==m+len(entries),'packed length')
        labels={c:i for i,c in enumerate(colors[:m])}
        b.check(len(labels)==m,'old branches identified')
        suffix=[labels.setdefault(c,len(labels)) for c in colors[m:]]
        empty=Branch.of(self.base,{},())
        tmp=Snapshot(self.base,self.branches+(empty,)*(len(labels)-m),self.route)
        next_state,spent=tmp._append(entries,suffix)
        return Snapshot(self.base,next_state.branches,next_state.route,self),spent
