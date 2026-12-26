"""Two self-contained simulation services. The generator never selects the hidden single-item intent."""
from dataclasses import dataclass
from itertools import product
import random

from . import core as u

check=u.check
SERVICES=("equipment","library")
N=8192
WORDS={"cancel":"release","return":"finish","all":"every","both":"duo"}


@dataclass(frozen=True)
class Record:
    token:str
    title:str
    place:str
    pending:bool


@dataclass(frozen=True)
class Case:
    records:tuple
    text:str
    index:int
    promote:bool

    def requests(self):
        return self.text," ".join(WORDS.get(x,x) for x in self.text.split())


def verb(item):
    return "cancel" if item.pending else "return"


def equipment(rng):
    rows=list(product(("drill","lathe"),("amber","cobalt")))
    rng.shuffle(rows)
    pending=set(rng.sample(range(4),2))
    items=tuple(Record("gear"+str(i),title,place,i in pending)
                for i,(title,place) in enumerate(rows))
    x,y=rng.sample(items,2)
    menu=(f"review booking {x.token}",f"review both bookings {x.token} {y.token}",
          f"review {x.title} at {x.place}",f"review all {x.title}",f"review all at {x.place}",
          f"review one {x.title}",f"{verb(x)} all {x.title}",f"{verb(x)} all at {x.place}")
    k=rng.randrange(len(menu))
    return Case(items,menu[k],k,True)


def library(rng):
    pending=set(rng.sample(range(5),2))
    items=tuple(Record("item"+str(i),rng.choice(("earth","sky")),
                 rng.choice(("birch","cedar","pine")),i in pending) for i in range(5))
    x,y,z=rng.sample(items,3)
    # At least one of the two topics occurs twice. Excluding one copy leaves a nonempty set.
    repeated=[row for row in items if sum(t.title==row.title for t in items)>1]
    exclude=rng.choice(repeated)
    menu=(f"review one {x.title} at {x.place}",f"review all {x.title} or {x.place}",
          f"review all {exclude.title} except {exclude.token}","return all loans","cancel both holds",
          f"review all loans except {x.token} {y.token} {z.token}",
          f"{verb(x)} all {x.title} except {y.token}",f"review one {x.title} or {x.place}")
    k=rng.randrange(len(menu))
    return Case(items,menu[k],k,False)


def request(seed,service,i):
    check(len(seed)==32 and service in SERVICES and 0<=i<N)
    rng=random.Random(seed+b"/crosscell/catalog/v1/"+service.encode()+i.to_bytes(4,"big"))
    return equipment(rng) if service=="equipment" else library(rng)


class Reader:
    """Only a list of aliases and three predetermined details are made available."""
    def __init__(self,case,text):
        self.__records={x.token:x for x in case.records}
        tokens=text.split()
        roster=[item.token for item in case.records]
        if case.promote:
            roster.sort(key=lambda key:int(key not in tokens))
        self.__order=tuple(roster)
        self.listed=False
        self.cursor=0

    def roster(self):
        check(not self.listed)
        self.listed=True
        return self.__order

    def detail(self,index):
        check(self.listed and index==self.cursor and index<3)
        self.cursor+=1
        return self.__records[self.__order[index]]
