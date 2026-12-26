"""Atomic complete-set selection with out-of-account stopping supervision."""
from dataclasses import dataclass
from itertools import combinations
import numpy as np

from prefix import Q
from moments import solve,quantize
from student.search import policy
from .gateway import check

MAX = 3
BUDGETS = (1,2,3)
MASKS = tuple(range(1,8))
BASIC = ("all","mentioned","state_words","attribute","mention_first","first")
LEARNED = ("set_full","member_full","member_stop")
TAGS = tuple(f"mask_{mask}" for mask in MASKS)
MAIN = TAGS[-1]
CANDIDATES = BASIC+LEARNED+TAGS


@dataclass(frozen=True)
class State:
    text:str
    mentions:tuple
    seen:tuple

    def groups(self):
        for n in range(1,len(self.seen)+1):
            yield from combinations(range(len(self.seen)),n)


def stats(row,pre,post):
    valid = row.pending or row.delivered
    status = (pre and row.pending) or (post and row.delivered)
    return tuple(map(int,(row.mentioned,row.pending,row.delivered,valid,status,
            row.title>0,row.title>1,row.full>0,row.options>0,row.options>1,
            row.title>0 and status,row.full>0 and status,row.title>0 and row.options>0)))


def features(state,indices):
    pre,post,many = policy.flags(state.text)
    base = [stats(o,pre,post) for o in state.seen]
    j,n,k = len(base),len(state.mentions),len(indices)
    inside = [v for i,v in enumerate(base) if i in indices]
    outside = [v for i,v in enumerate(base) if i not in indices]
    values = [1,pre,post,many,j,n-j,n==1,n>3,j==n,k,k==1,k==2,k==3,
              k==j,many and k>1,not many and k>1,
              sum(state.mentions),sum(state.mentions[j:]),pre and k>1,post and k>1]
    for i in range(len(base[0])):
        count = sum(row[i] for row in inside)
        missed = sum(row[i] for row in outside)
        values.extend((count,count==k,missed>0,k>1 and count==k,not missed and count>0))
    return tuple(map(int,values))


def dot(row,weights):
    return sum(a*b for a,b in zip(row,weights,strict=True))


def rank(state,weights):
    # A lower cardinality and earlier observed positions win exact ties.
    scored = [(dot(features(state,group),weights),group) for group in state.groups()]
    scored.sort(key=lambda item:-item[0])
    top,chosen = scored[0]
    gap = top-scored[1][0] if len(scored)>1 else 0
    return chosen,top,gap


def stopping(state,limit,ranking):
    chosen,score,gap = ranking
    j = len(state.seen)
    more = policy.features(state.seen,state.text,state.mentions)[1]
    return tuple(map(int,(*more,limit,limit-j,limit==3,len(chosen),len(chosen)==j,
               min(score,Q)*4>=Q,score*2>=Q,score*4>=3*Q,score>=Q,
               gap*4>=Q,gap*2>=Q,j==1 and score*2>=Q,limit<len(state.mentions))))


def moments(rows):
    check(bool(rows))
    x = np.asarray([a for a,b in rows],dtype=np.int64)
    y = np.asarray([b for a,b in rows],dtype=np.int64)
    check(np.isin(y,(-1,0,1)).all())
    return x.T@x,x.T@y


def head(data):
    a,b = moments(data)
    return tuple(quantize(solve(a,b[:,None]))[0])


def compatible(row,text):
    pre,post,_ = policy.flags(text)
    return bool((row.pending and pre) or (row.delivered and post))


def fixed(state,name):
    if name=="first":
        return (0,)
    if name=="all":
        return tuple(range(len(state.seen)))
    stated = tuple(j for j,row in enumerate(state.seen) if row.mentioned)
    if name=="mentioned" or (name=="mention_first" and stated):
        return stated
    if name=="state_words":
        return tuple(j for j,row in enumerate(state.seen) if
                     row.mentioned or (compatible(row,state.text) and row.title>0))
    check(name in ("attribute","mention_first"))
    tuples = [(int(v.mentioned),int(compatible(v,state.text)),min(v.full,2),
               min(v.title,3),min(v.options,3),int(v.pending or v.delivered)) for v in state.seen]
    best = max(tuples)
    tied = tuple(j for j,key in enumerate(tuples) if key==best)
    if policy.flags(state.text)[2]:
        return stated or tied
    return tied[:1]


def run(name,text,mentions,budget,take,models):
    check(name in CANDIDATES and budget in BUDGETS and bool(mentions))
    if name=="mentioned" and not any(mentions):
        return ()
    rows,member = [],[]
    limit = min(len(mentions),budget)
    for j in range(limit):
        rows.append(take(j))
        state = State(text,mentions,tuple(rows))
        if name in BASIC:
            if (j+1==limit or name=="first" or
                    (name in ("mentioned","mention_first") and any(mentions)
                     and not any(mentions[j+1:]))):
                return fixed(state,name)
        elif name.startswith("member"):
            keep,more = policy.action(rows,text,mentions,models["member"])
            if keep:
                member.append(j)
            if j+1==limit or (name=="member_stop" and not more):
                return tuple(member)
        else:
            key = MAIN if name=="set_full" else name
            ranking = rank(state,models[key]["set"])
            if j+1==limit:
                return ranking[0]
            if name!="set_full":
                gain = dot(stopping(state,limit,ranking),models[key]["stop"])
                if 50*gain<=(limit-j-1)*Q:
                    return ranking[0]
    raise AssertionError("termination")
