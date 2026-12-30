"""Read-only projections of the frozen feature model and an explicit binary-clause alternative."""
from dataclasses import dataclass
from pathlib import Path
import sys,json,hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'span_relation'
sys.path.insert(0,str(OLD))
import roles as R
FIELD=R.FIELD
NAMES=FIELD['names']
ENTRIES=FIELD['entries']
BOUND=('bound_flow','bound_direct','strict_flow','strict_direct')


@dataclass(frozen=True)
class View:
    """Share the fixed vocabulary. Versions contain only disabled semantic columns."""
    disabled:frozenset=frozenset()
    def active(self,w):
        c=ENTRIES.get(w,-1)
        return -1 if c in self.disabled else c
    def minus(self,name):
        return View(self.disabled|{NAMES.index(name)})


def readonly(obj,q,field=View(),scored=None):
    """Equivalent to Relation.predict on the unedited field. No nested mutation."""
    kind,s=obj.scores(q) if scored is None else scored
    if s is None:return kind,-1,0,[(-1,-1)]*len(R.ROUTES)
    base,exp=s[R.PARENT],s[R.EXP]
    pick=lambda t:obj.span[int(np.argmax(t))]
    x,y=pick(base),pick(exp)
    query=R.parse(q,field)
    if not query:return kind,-1,0,[x,y,x,x,x,x,x,y,y,x]
    z,n=obj.add(query,field)
    return kind,query[1],n,[x,y,*(pick(base+v) for v in z[:5]),pick(exp+z[4]),pick(exp+z[5]),x]


def name(x):
    return x.isalpha() and x[:1].isupper() and x[1:].islower()


def ask(q):
    """Closed grammar. Resolve the entity position before testing a predicate alias."""
    w=[t.group() for t in R.TOK.finditer(q)]
    if w[-1:]==['?']:w=w[:-1]
    lo=[t.lower() for t in w]
    if len(w)==3 and lo[0]=='who':
        v,k,role=1,2,0
    elif len(w)==4 and lo[0]=='who' and lo[1] in R.DO:
        v,k,role=3,2,1
    elif len(w)==5 and lo[:2]==['by','whom'] and lo[2] in R.BE:
        v,k,role=4,3,0
    elif len(w)==5 and lo[0]=='who' and lo[1] in R.BE and lo[4]=='by':
        v,k,role=3,2,0
    elif len(w)==5 and lo[0]=='who' and lo[1] in R.BE and lo[3]=='by':
        v,k,role=2,4,1
    else:return
    if not name(w[k]) or not w[v].islower() or lo[v] not in ENTRIES:return
    return ENTRIES[lo[v]],role,w[k]


CUT={'.',',',';','!','?','and','but','while','then'}
ADV={'quietly','openly','later','often','once','suddenly','eventually'}


def edges(obj):
    """Closed binary clauses with one-word subject and object, in active or passive voice."""
    left=0
    for end in range(len(obj.w)+1):
        if end<len(obj.w) and obj.l[end] not in CUT:continue
        ix=[k for k in range(left,end) if obj.l[k] not in ADV]
        left=end+1
        if len(ix)==3:passive=0
        elif len(ix)==5 and obj.l[ix[1]] in R.BE and obj.l[ix[3]]=='by':passive=1
        else:continue
        u,v=ix[0],ix[-1]
        k=ix[1+passive]
        right=ix[3] if passive else k
        if not name(obj.w[u]) or not name(obj.w[v]) or obj.s[u]!=obj.s[v]:continue
        if not obj.w[k].islower() or obj.l[k] not in ENTRIES:continue
        positions=(u,v)
        actor,patient=(positions[t] for t in FIELD['role_to_side'][passive])
        yield ENTRIES[obj.l[k]],actor,patient,k,right


class Bound(R.Relation):
    """Bind the complementary role to the same clause before giving any bonus."""
    def __init__(self,doc):
        super().__init__(doc)
        self.edges=tuple(edges(self)) if self.parts else ()
        self.units={ij:j for j,(ij,_) in enumerate(self.parts)}
    def match(self,q,view=View()):
        query=ask(q)
        if query is None or query[0] in view.disabled:return {}
        col,role,other=query
        keep={}
        for e,u,v,k,r in self.edges:
            if e!=col:continue
            pick,anchor=(u,v) if role==0 else (v,u)
            if self.w[anchor]!=other or abs(k-anchor)>FIELD['max_anchor']:continue
            d=k-1-pick if pick<k else pick-1-r
            if not 0<=d<FIELD['max_span']:continue
            j=self.units.get((pick,pick+1))
            if j is not None:keep[j]=min(d,keep.get(j,d))
        return keep
    def read(self,q,view=View(),scored=None):
        kind,s=self.scores(q) if scored is None else scored
        if s is None:return [(-1,-1)]*len(BOUND)
        base=s[R.PARENT]
        keep=self.match(q,view)
        candidates={self.doc[slice(*self.span[j])] for j in keep}
        gains=FIELD['gain']
        soft=[];strict=[]
        for kernel in ('flow','direct'):
            z=np.zeros_like(base)
            for j,d in keep.items():z[j]=gains[0]*R.side_weight(d,kernel)+gains[1]
            scores=base+z
            soft.append(self.span[int(scores.argmax())])
            if len(candidates)!=1:strict.append((-1,-1))
            else:strict.append(self.span[max(keep,key=lambda j:(scores[j],-j))])
        return soft+strict
