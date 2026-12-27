import unittest
from collections import Counter
from ..direct_compose_state.simulator import Action,Engine,BaseModel,DB
from ..direct_compose_state.replay import PathData
from .dedup import local,remove,filtered,RULES
from .evaluate import ceilings


class Record(BaseModel):
    count: int


class Store(DB):
    rows: dict[str,Record]


class Model:
    def add(self,n):
        self.db.rows["item"].count += n

    def verify(self,n):
        if self.db.rows["item"].count!=n:
            raise ValueError("mock")


def add(n):
    return Action("add",dict(n=n))


class Test(unittest.TestCase):
    def setUp(self):
        self.e = Engine(Store(rows={"item":Record(count=0)}),Model,frozenset(("add","verify")))

    def row(self,actions,errors=None):
        outcomes = errors if errors is not None else (False,)*len(actions)
        return local(self.e,PathData(tuple(actions),outcomes,(),Counter()))

    def test_distinct(self):
        row = self.row([add(1),add(2),add(1),add(1)])
        self.assertEqual(remove(row,"adjacent"),(3,))
        self.assertEqual(remove(row,"first"),(2,3))
        self.assertEqual(remove(row,"last"),(0,2))
        self.assertEqual(remove(row,"clean"),(2,3))

    def test_exception(self):
        row = self.row([add(1),add(1),Action("verify",dict(n=2))])
        for mode in RULES:
            indices,state,count = filtered(self.e,row,mode)
            self.assertEqual(indices,(0,1,2))
            self.assertEqual(state,row.replay.end)
            self.assertEqual(count["fallback"],1)

    def test_preserve_failed(self):
        row = self.row([add(1)]*3,(False,True,False))
        self.assertEqual(remove(row,"clean"),())
        self.assertEqual(remove(row,"adjacent"),())
        self.assertEqual(remove(row,"first"),(2,))

    def test_two_worlds(self):
        row = self.row([add(1)]*2)
        _,state,_ = filtered(self.e,row,"first")
        self.assertNotEqual(state,row.replay.end)
        for target in (state,row.replay.end):
            self.assertEqual(ceilings(self.e,row,target)["duplicate"],1)
        self.assertEqual(ceilings(self.e,row,())["duplicate"],0)
        self.assertEqual(ceilings(self.e,row,())["any"],1)

    def test_limit(self):
        row = self.row([add(1)]*13)
        self.assertEqual(ceilings(self.e,row,()),{"unresolved":1})
