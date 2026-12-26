"""The selector sees only a current root's active packet view."""
from dataclasses import dataclass

from ..direct_tree import codec
from ..model import check


CAPACITIES = (1,2,3,4,7)
DELAYS = (0,32,128,512,2048)
CLOCKED = ((1,128),(7,0),(1,512))
GROUPS = ((0,3,4),(1,5),(2,6))
STAR,TREE = 0,1
STAR_TOKEN,TREE_TOKEN = 5040,0
REPEATS = 3


@dataclass(frozen=True)
class Star:
    # Ordered by the seven global owner slots. Counts, packet bodies and replies.
    local: tuple
    replies: tuple

    def lengths(self):
        check(len(self.local)==len(self.replies)==7 and all(len(x)==27 for x in self.replies)
              and all(1<=n<=512 for n,_ in self.local),"star view")
        return tuple(20+len(raw) for _,raw in self.local)


@dataclass(frozen=True)
class Tree:
    # Individual summary lengths have already been decoded from the three incoming groups.
    leaves: tuple
    upload: tuple
    projection: tuple


def recompress(view):
    summaries,terms = [],[]
    for group in GROUPS:
        local = [view.local[i] for i in group]
        wire = [view.replies[i] for i in group]
        combined = codec.combine(codec.pool([codec.read_owner(*x) for x in local]))
        summaries.append(20+min(len(codec.bundle(local)),len(combined)))
        terms.append(20+min(27*len(group),len(codec.reply(wire))))
    return tuple(summaries),tuple(terms)


def bounds(u):
    check(len(u)==7 and all(type(x) is int and 171<=x<=343 for x in u),"owner lengths")
    lo = tuple(58+6*len(g) for g in GROUPS)
    hi = tuple(20+sum(u[i]-16 for i in g) for g in GROUPS)
    lower = tuple(22+10*len(g) for g in GROUPS)
    upper = tuple(20+27*len(g) for g in GROUPS)
    return (lo,lower),(hi,upper)


def visit(view):
    if isinstance(view,Tree):
        u = view.leaves
        lo,hi = bounds(u)
        check(len(view.upload)==len(view.projection)==3,"relay view")
        for a,b,z in zip(lo,hi,(view.upload,view.projection),strict=True):
            check(all(type(d) is int and i<=d<=j for d,i,j in zip(z,a,b,strict=True)),"relay bounds")
    else:
        check(isinstance(view,Star),"observation")
        u = view.lengths()
        lo,hi = bounds(u)
    return u,lo,hi


def load(k,sizes):
    return max(k*max(sizes),sum(sizes))


def star_cost(u,k,b):
    return load(k,u)+max(k,7)*278+5*k*b


def tree_cost(u,groups,k,b):
    h,q = groups
    leaf = max(k*max(u[3:]),u[3]+u[4])+max(k,2)*278
    top = load(k,h)+load(k,q)+max(k,3)*231
    return leaf+top+10*k*b


def choose(view,k,b,lazy):
    check(type(k) is int and k>=1 and type(b) is int and b>=0,"capacity and latency")
    u,low,high = visit(view)
    direct = star_cost(u,k,b)
    if isinstance(view,Tree):
        source,branch = (view.upload,view.projection),"observed"
    else:
        if lazy and tree_cost(u,low,k,b)>=direct:
            return STAR,"lower"
        if lazy and tree_cost(u,high,k,b)<direct:
            return TREE,"upper"
        source,branch = recompress(view),"packed"
    return (TREE if tree_cost(u,source,k,b)<direct else STAR),branch
