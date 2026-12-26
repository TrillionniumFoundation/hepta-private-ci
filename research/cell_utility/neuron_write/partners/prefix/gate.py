"""Text-only controls and explicitly marked workspaces for a fully public simulation."""
from collections import Counter
from ..policy import SIZE,PEERS,rng
from ...context.route import select,KEEP
from ...context.boundary import Clause
from ...directory.routing import Directory,FULL,encode,need
from ...scope.registry import words,occurrences,MARK

BINS = (1,2,4,8,16,48)
PLAIN = ("clause","member","prefix")
METHODS = PLAIN+tuple("space"+str(n) for n in BINS)+("shift","missing")
INTRO = "Here is another question. "


def workspace(seed,e):
    seq = sorted(PEERS)
    rng(seed,"workspace",e).shuffle(seq)
    return {n:tuple(i*n//SIZE for i in seq) for n in BINS}


def classify(g,text,x):
    j,kind = g.classify(text)
    if j<0:
        return
    if kind=="literal":
        return j,kind,x
    i, = occurrences(x,g.names[j])
    seq = x[:i]+(MARK,)+x[i+len(g.names[j]):]
    count = next(n for n in g.lengths if n<=len(seq) and seq[-n:] in g.map)
    return j,kind,x[len(seq)-count:]


def choose(matches,grants):
    out = {}
    for method in METHODS:
        rows = {}
        for i,(j,kind,_) in matches.items():
            if method=="clause" and kind not in KEEP:
                continue
            if method=="prefix" and kind in ("literal","complete"):
                continue
            if method not in PLAIN and i not in grants[method]:
                continue
            rows[i] = (1+int(kind=="literal"),32*i+j)
        out[method] = select(rows.values())
    need(out["member"]==out["space1"] and out["missing"]==-1)
    return out


class Catalog:
    def __init__(self,cases,table,seed,e):
        self.gates = [Clause(cases[j:j+8],table) for j in range(0,len(cases),8)]
        self.directory = Directory(FULL,[encode(FULL,i,1,g) for i,g in enumerate(self.gates)])
        self.all = dict.fromkeys(PEERS,1)
        groups = workspace(seed,e)
        self.grants = []
        for caller in sorted(PEERS):
            grant = {"space"+str(n):{i for i in PEERS if tags[i]==tags[caller]}
                     for n,tags in groups.items()}
            grant.update(shift={i for i in PEERS if groups[8][i]==(groups[8][caller]+1)%8},
                         missing=frozenset())
            self.grants.append(grant)

    def route(self,text,session):
        x = words(text)
        matches = {i:record for i in sorted(self.directory.peers(0,text,self.all)|{0})
                   if (record:=classify(self.gates[i],text,x)) is not None}
        return choose(matches,self.grants[session]),matches


def symbolic(catalog,session,matches):
    # Same suffix for all conditions, and owner identities only in the explicit workspaces.
    return choose({i:(j,"sentence",x) for i,(j,kind,x) in matches.items()},catalog.grants[session])


def conflict(pairs):
    """An arbitrary binary intervention rule on a key must misclassify at least the minority."""
    groups = Counter()
    for key,kind in pairs:
        groups[key,kind] += 1
    keys = {k for k,kind in groups}
    return dict(distinct=len(keys),mixed=sum(groups[k,0]*groups[k,1]>0 for k in keys),
                errors=sum(min(groups[k,0],groups[k,1]) for k in keys))
