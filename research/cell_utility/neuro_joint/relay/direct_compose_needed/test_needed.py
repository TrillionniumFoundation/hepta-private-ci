import unittest
from itertools import permutations,product
from fractions import Fraction as F
from ..direct_compose_rank.candidate import Candidate
from ..direct_compose_exit.force import Controller
from .request import distinguish,alternatives,dispatch
from .replay import provider,path


def mock():
    model = {}
    for mode,d in (("local",13),("parity",21),("state",21)):
        model[mode] = dict(normal=[F((j*j+7*j+5)%19,17) for j in range(d)])
    return Controller(dict(order=(0,1,2),models=model))


def group(values):
    return tuple(Candidate(1,1,False,False,v) for v in values)


class Test(unittest.TestCase):
    def test_partition(self):
        metadata = {i:(1,1,0) for i in range(3)}
        self.assertEqual(len(alternatives(metadata,{},{})),5)
        self.assertEqual(len(alternatives(metadata,{0:2,1:2,2:3},{})),2)
        self.assertEqual(len(alternatives(metadata,{0:2,1:2,2:3},{0:b"ab",1:b"cd"})),1)
        self.assertEqual(len(alternatives(metadata,{0:2,1:2,2:3},{0:b"ab",1:b"ab"})),1)
        self.assertEqual(alternatives({0:(1,0,0),1:(2,0,1)},{},{}),((1,-1,-1),))

    def test_pair(self):
        outcomes = {(1,1,1):0,(1,0,0):1,(0,1,0):0,(0,0,1):1,(0,0,0):1}
        self.assertEqual(distinguish(outcomes,(0,1,2)),(0,2))

    def test_length(self):
        ctrl = mock()
        order = (0,lambda first:1)
        a = group((b"ab",b"cd",b"cd"))
        b = group((b"ab",b"cd",b"ab"))
        for data,winner in ((a,1),(b,0)):
            _,i,usage = dispatch(ctrl,"majority","attached",order,provider(data))
            self.assertEqual(i,winner)
            self.assertGreater(usage["state_queries"],0)
        c = group((b"a",b"bbb",b"cc"))
        _,i,usage = dispatch(ctrl,"majority","attached",order,provider(c))
        self.assertEqual(i,0)
        self.assertEqual(usage["state_queries"],0)
        self.assertEqual(usage["length_bytes"],12)

    def test_exhaustive(self):
        ctrl = mock()
        pool = (Candidate(0,0,False,False,b"[]"),Candidate(2,1,True,True,b"ab"),
                Candidate(1,1,False,False,b"ab"),Candidate(1,1,False,False,b"cd"),
                Candidate(4,1,False,False,b"x"))
        for data in product(pool,repeat=3):
            for rule in ("majority","both","state_normal"):
                for a,b,_ in permutations(range(3)):
                    senders,winner,orig,cost = path(ctrl,rule,(a,lambda _,b=b:b),data)
                    for row in cost.values():
                        self.assertLessEqual(row["state_queries"],len(senders))
                        self.assertLessEqual(row["state_queries"],orig["query"])
                        self.assertEqual(row["replies"],len(senders))

    def test_unactivated(self):
        query = provider(group((b"abc",b"abc",b"def")))
        for kind in ("length","raw","framed"):
            with self.assertRaises(ValueError):
                query(2,kind)
