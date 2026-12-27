import itertools
import unittest
from collections import Counter

from ..direct_compose_state.simulator import Action,BaseModel,DB,Engine
from .search import advance,viable,MODES,search


class Cell(BaseModel):
    values: list[int]


class Store(DB):
    rows: dict[str,Cell]


class Simulator:
    def put(self,n):
        self.db.rows["row"].values.append(n)
        if n<0:
            raise ValueError("negative")


def call(n):
    return Action("put",dict(n=n))


def brute(sources,word):
    possible = set()
    marks = [(i,j) for i,seq in enumerate(sources) for j in range(len(seq))]
    for perm in itertools.permutations(marks,len(word)):
        if tuple(sources[i][j] for i,j in perm)!=word:
            continue
        single = len({i for i,_ in perm})<=1
        ordered = all(i!=k or j<l for (i,j),(k,l) in itertools.combinations(perm,2))
        possible.add("pool")
        if ordered:
            possible.add("weave")
        if single:
            possible.add("reorder")
        if ordered and single:
            possible.add("prune")
    return possible


class Test(unittest.TestCase):
    def setUp(self):
        self.e = Engine(Store(rows={"row":Cell(values=[])}),Simulator,frozenset(["put"]))

    def solve(self,sources,word,maximum=3,cap=16384):
        streams = tuple(tuple(map(call,s)) for s in sources)
        target = self.e.replay(tuple(map(call,word))).end
        return search(self.e,streams,target,maximum,cap)

    def test_frontier(self):
        pairs = tuple(itertools.product(range(2),repeat=2))
        for sources in itertools.product(pairs,pairs,((0,),)):
            counts = list(map(Counter,sources))
            for length in range(4):
                for word in itertools.product(range(2),repeat=length):
                    f = ((0,0,0),)
                    for a in word:
                        f = advance(sources,f,a)
                    hist = Counter(word)
                    if hist<=sum(counts,Counter()):
                        allowed = viable(counts,f,hist)
                        self.assertEqual({k for k in allowed if allowed[k]},brute(sources,word))

    def test_execution(self):
        for streams in (((0,1),(1,0),(2,)),((1,0),(2,),(0,))):
            for length in range(4):
                for word in itertools.product(range(3),repeat=length):
                    res = self.solve(streams,word)
                    self.assertFalse(res.cut)
                    self.assertEqual(res.lengths,dict.fromkeys(brute(streams,word),length))

    def test_duplicate(self):
        r = self.solve(((0,),(0,),(1,)),(0,0))
        self.assertEqual(r.beyond_one,{"pool":True,"weave":True})

    def test_error_and_cap(self):
        s = ((0,1),(-1,),(2,))
        self.assertTrue(self.solve(s,(0,),cap=0).cut)
        self.assertEqual(self.solve(s,(),cap=0).lengths,dict.fromkeys(MODES,0))
        r = self.solve(s,(0,2))
        self.assertGreater(r.invalid,0)
        self.assertEqual(r.lengths,{"pool":2,"weave":2})
        self.assertEqual(self.solve(s,(0,2),maximum=1).lengths,{})
