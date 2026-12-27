import unittest
from .simulator import Action,Quiet,BaseModel,DB,Engine,Overlay
from .replay import collect


class Cell(BaseModel):
    items: list[int]


class Store(DB):
    cells: dict[str,Cell]


class Mock:
    def add(self,key,n,fail=False):
        self.db.cells[key].items.append(n)
        if fail:
            raise ValueError("synthetic")

    def make(self,key):
        self.db.cells[key] = Cell(items=[])


class Check(unittest.TestCase):
    def setUp(self):
        self.e = Engine(Store(cells={"a":Cell(items=[1])}),Mock,frozenset(("add","make")))

    def test_isolation(self):
        t = self.e.start()
        self.e.apply(t,Action("make",dict(key="b")))
        self.e.apply(t,Action("add",dict(key="a",n=5)))
        self.assertEqual(list(t.db.cells),["a","b"])
        self.assertEqual(len(t.db.cells),2)
        self.assertEqual(self.e.base.cells["a"].items,[1])
        self.assertNotIn("b",self.e.base.cells)
        self.assertEqual(self.e.start().db.cells["a"].items,[1])

    def test_partial(self):
        actions = (Action("add",dict(key="a",n=7,fail=True)),Action("make",dict(key="b")))
        self.e.audit(actions)
        changed = self.e.replay(actions)
        self.assertEqual((changed.partial,changed.mutation_steps),(1,2))
        restored = self.e.replay(actions,rollback=True)
        self.assertEqual(restored,self.e.replay(actions,rollback=True,full=True))
        self.assertEqual(restored.end,self.e.replay(actions[1:]).end)
        self.assertNotEqual(restored.end,changed.end)

    def test_deny(self):
        with self.assertRaises(ValueError):
            self.e.replay((Action("calculate",{}),))
        with self.assertRaises(NotImplementedError):
            del Overlay({})["a"]

    def test_matching(self):
        calls = [dict(name=name,id=i,arguments={}) for i,name in enumerate(
                 ("get_user_details","calculate","book_reservation","cancel_reservation"))]
        records = [dict(role="assistant",tool_calls=calls)]+[dict(role="tool",id=i) for i in range(4)]
        records[4]["execution_status"] = "rejected"
        parse = lambda:collect("airline",{},dict(messages=records))
        self.assertEqual(parse().writes,(Action("book_reservation",{}),))
        self.assertFalse(parse().problems)
        records[3]["id"] = 0
        self.assertIn("response_pair",parse().problems)
        calls[1]["name"] = "missing"
        self.assertIn("unknown",parse().problems)

    def test_logging_surface(self):
        for fn in (Quiet().debug,Quiet().info,Quiet().warning):
            self.assertIsNone(fn("mock"))

    def test_scope(self):
        task = {"initial_state":{"history":["example"]},"evaluation_criteria":{"env_assertions":[1]}}
        self.assertEqual(collect("airline",task).problems,("initialization","assertions"))
        task = {"evaluation_criteria":{"actions":[]}}
        self.assertEqual(collect("retail",task).problems,())
