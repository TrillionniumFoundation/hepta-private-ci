"""Integrate the fixed simulator by enumerating the choices its generator actually requests."""
from collections import Counter
from functools import lru_cache
from itertools import combinations,permutations,product
from math import factorial

import numpy as np

from ..student_teacher_crosscell import act,judge

u,src,view,check=act.u,act.gen,act.policy,act.check
GEAR=tuple(product(("drill","lathe"),("amber","cobalt")))
TOPIC=("earth","sky")
BRANCH=("birch","cedar","pine")


class Forced:
    """A deterministic choice oracle. No independent panel, seed or teacher-only metadata."""
    def __init__(self,attributes,pending,picks,exclude,k):
        self.attributes=attributes
        self.pending=pending
        self.picks=picks
        self.exclude=exclude
        self.k=k
        self.at=0

    def shuffle(self,items):
        check(sorted(items)==sorted(self.attributes))
        items[:]=self.attributes

    def sample(self,items,n):
        if type(items) is range:
            check(n==2)
            return self.pending
        check(len(self.picks)==n and len(set(self.picks))==n)
        return tuple(items[i] for i in self.picks)

    def choice(self,items):
        if self.at==10:
            item=next(w for w in items if w.token=="item"+str(self.exclude))
            self.at+=1
            return item
        value=self.attributes[self.at//2][self.at%2]
        check(value in items)
        self.at+=1
        return value

    def randrange(self,n):
        check(n==8 and self.at in (0,11))
        return self.k


def words(vocabulary):
    # A string has one representative per joint renaming. Number of preimages
    # is the ordered number of choices of distinct symbols for its used alphabet.
    counts=Counter()
    for seq in product(vocabulary,repeat=5):
        serial={}
        key=tuple(vocabulary[serial.setdefault(v,len(serial))] for v in seq)
        counts[key]+=1
    check(sum(counts.values())==len(vocabulary)**5)
    for key,n in counts.items():
        check(n==factorial(len(vocabulary))//factorial(len(vocabulary)-len(set(key))))
    return counts


def selectors(topics):
    repeated=[j for j,v in enumerate(topics) if topics.count(v)>1]
    default=repeated[0]
    cells=range(5)
    for k in (0,1,7):
        for x in cells:
            others=[j for j in cells if j!=x]
            yield (x,*others[:2]),default,k,12
    for idx in repeated:
        yield (0,1,2),idx,2,60//len(repeated)
    for k in (3,4):
        yield (0,1,2),default,k,60
    for items in combinations(cells,3):
        yield items,default,5,6
    for x,y in permutations(cells,2):
        z=next(t for t in cells if t not in (x,y))
        yield (x,y,z),default,6,3


def appointments():
    for rows in permutations(GEAR):
        for pending in combinations(range(4),2):
            for picks in permutations(range(4),2):
                for k in range(8):
                    yield src.equipment(Forced(rows,pending,picks,None,k)),1


def library():
    places=words(BRANCH)
    for topics,count in words(TOPIC).items():
        choices=list(selectors(topics))
        check(all(sum(y for _,_,k,y in choices if k==i)==60 for i in range(8)))
        for locations,mult in places.items():
            rows=tuple(zip(topics,locations,strict=True))
            for pending in combinations(range(5),2):
                for ids,exclude,k,n in choices:
                    yield src.library(Forced(rows,pending,ids,exclude,k)),count*mult*n


def scan(case,text):
    reader=src.Reader(case,text)
    roster=reader.roster()
    visible=tuple(reader.detail(j) for j in range(3))
    tokens=text.split()
    marks=tuple(int(key in tokens) for key in roster)
    fields=tuple(view.Row(bool(marks[i]),row.pending,not row.pending,int(row.title in tokens),
                    int(row.title in tokens),int(row.place in tokens)) for i,row in enumerate(visible))
    flags=view.r.policy.flags(text)
    raw=view.grammar(text,roster,visible)
    return flags,marks,fields,raw


@lru_cache(maxsize=None)
def encode(flags,marks,fields):
    text=" ".join(word for word,yes in zip(("cancel","return","both"),flags,strict=True) if yes)
    state=view.r.State(text,marks,fields)
    x=np.array([view.r.features(state,group) for group in view.GROUPS],np.uint8)
    return x.tobytes(),view.simple(state)


def integrate(generator):
    aggregate=[{},{}]
    ceilings=[0,0]
    groups=[0]*8
    count=0
    for case,n in generator():
        count+=1
        groups[case.index]+=60*n
        possible=judge.outcomes(case)
        weight=60*n//len(possible)
        check(weight*len(possible)==60*n)
        for k,text in enumerate(case.requests()):
            flags,marks,fields,raw=scan(case,text)
            item,control=encode(flags,marks,fields)
            if item not in aggregate[k]:
                aggregate[k][item]=[[0]*8,control]
            rows,previous=aggregate[k][item]
            check(previous==control)
            for j in possible:
                rows[j]+=weight
            check((raw in possible)==any(j<7 for j in possible))
            ceilings[k]+=int(raw in possible)*weight
    check(len(set(groups))==1 and ceilings[0]==ceilings[1])
    return aggregate,dict(rows=count,weight=sum(groups),classes=groups,grammar=ceilings[0])
