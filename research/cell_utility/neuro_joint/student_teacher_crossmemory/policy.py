"""Nested count estimates. Domain-specific histories are used only as audit keys."""
from collections import Counter,defaultdict
from itertools import permutations
from struct import pack
from .tracking import check
from ..student_teacher_crossturn import cell

SINGLE = ("000","111","222")
ALL = tuple("".join(order) for order in permutations("012"))
CHOICES = SINGLE+ALL
WINDOWS = ("front","tail","middle")
KEYS = ("C","H","R","L")


def position(window,j,n,size):
    check(0<=j<n<=size)
    if window=="front":
        return j
    if window=="tail":
        return j+size-n
    check(window=="middle")
    return (2*j+1)*size//(2*n)


def select(records,slots,window):
    multiplicity = Counter(tag for _,tag,_,_ in slots)
    picked = []
    seen = Counter()
    for index,tag,_,_ in slots:
        row = []
        for session in records[tag]:
            offset = index if window=="front" else position(window,seen[tag],multiplicity[tag],len(session))
            row.append(session[offset])
        picked.append(tuple(row))
        seen[tag] += 1
    check(len(picked)==24)
    return picked


def backoff(table,key,previous):
    if key not in table:
        return previous
    n = table[key]
    return tuple((count+3*prior)/(3+sum(n)) for count,prior in zip(n,previous,strict=True))


def head(lessons):
    check(len(lessons)==24)
    deeper = [defaultdict(lambda:[0,0,0]),defaultdict(lambda:[0,0,0])]
    for point in lessons:
        for table,k in zip(deeper,(point.context.history,point.context.roles),strict=True):
            table[k][min(2,point.truth)] += 1
    early = cell.cell((point.context.c,min(point.truth,2)) for point in lessons)
    return early,dict(deeper[0]),dict(deeper[1])


def encode(model):
    coarse,history,roles = model
    body = bytearray(coarse)
    a = len(body)
    body.append(len(history))
    for key,row in sorted(history.items()):
        body.extend(pack(">H3B",key,*row))
    b = len(body)
    body.append(len(roles))
    for key,row in sorted(roles.items()):
        body.extend(pack(">H",len(key)))
        body.extend(key)
        body.extend(bytes(row))
    return bytes(body),(a,b,len(body))


def forecast(state,model):
    coarse,hist,role = model
    base = cell.predict(coarse,state.c)
    recent = backoff(hist,state.history,base)
    full = backoff(role,state.roles,recent)
    probs = (base,recent,full)
    supports = (any(coarse[3*state.c:3*(state.c+1)]),state.history in hist,state.roles in role)
    check(all(sum(p)==1 and min(p)>0 for p in probs))
    return tuple((p,p[2]*5>=1,registered) for p,registered in zip(probs,supports,strict=True))
