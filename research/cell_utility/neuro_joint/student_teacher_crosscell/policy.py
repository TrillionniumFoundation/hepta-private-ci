"""Only read the current request, aliases and first three details. No hidden label or case index."""
from dataclasses import dataclass
import itertools

import numpy as np

from . import core as u

r=u.m.r
GROUPS=tuple(v for k in range(1,4) for v in itertools.combinations(range(3),k))
BASIC=("first","attribute","old_prefix","old_scope","grammar")


@dataclass(frozen=True)
class Row:
    mentioned:bool
    pending:bool
    delivered:bool
    title:int
    full:int
    options:int


def projected(text,roster,items):
    tokens=set(text.split())
    marks=tuple(int(key in tokens) for key in roster)
    rows=tuple(Row(bool(marks[i]),x.pending,not x.pending,int(x.title in tokens),
                   int(x.title in tokens),int(x.place in tokens)) for i,x in enumerate(items))
    state=r.State(text,marks,rows)
    return state,np.array([r.features(state,group) for group in GROUPS],np.int64)


def simple(state):
    pre,post,many=r.policy.flags(state.text)
    points=[8*int(o.mentioned)+4*int((pre and o.pending) or (post and o.delivered))
            +2*o.title+o.options for o in state.seen]
    ids=tuple(i for i,x in enumerate(points) if x==max(points))
    return GROUPS.index(ids if many else ids[:1])


def grammar(text,roster,items):
    # Extra grammar information. Read only returned rows. Any designated option among
    # indistinguishable single matches has the same chance under uniform hidden intent.
    tokens=set(text.split())
    names=tokens&set(roster)
    included="except" not in tokens
    category=tokens&{"drill","lathe","earth","sky"}
    site=tokens&{"amber","cobalt","birch","cedar","pine"}
    eligible=[]
    for i,row in enumerate(items):
        if names and (row.token in names)!=included:
            continue
        if tokens&{"cancel","release"} and not row.pending:
            continue
        if tokens&{"return","finish"} and row.pending:
            continue
        if "or" in tokens:
            if row.title not in category and row.place not in site:
                continue
        elif (category and row.title not in category) or (site and row.place not in site):
            continue
        eligible.append(i)
    if not eligible:
        return 0
    selected=eligible if tokens&{"all","both","every","duo"} else eligible[:1]
    return GROUPS.index(tuple(selected))


def observe(service,text):
    roster=service.roster()
    items=tuple(service.detail(j) for j in range(3))
    state,x=projected(text,roster,items)
    return x,simple(state),grammar(text,roster,items)


def predict(x,weights,prior,attribute,expert):
    # The only arguments used by a trained head are the projected matrix and trained constants.
    sig=u.signature(x)
    learned=weights[:,sig].reshape(-1,u.N)
    chosen=(learned@x.T).argmax(axis=1)
    a,b=(prior@x.T).argmax(axis=1)
    return np.array([*chosen,0,attribute,a,b,expert],dtype="u1")
