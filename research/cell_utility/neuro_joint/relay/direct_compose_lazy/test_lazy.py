from unittest import TestCase
from prefix import encoded
from ..direct_compose_state.simulator import BaseModel,DB
from .study import Index,one,order_state
from .lazy import Lazy,occupancy
import json


class A(BaseModel):
    x: int


class Q(DB):
    a: dict[str,A]


class Test(TestCase):
    def setUp(self):
        self.model = Q(a={str(i):A(x=i) for i in range(64)})
        self.ref = Index.from_base(self.model)
        self.frames = [(i%3,encoded([("a",str(i),json.dumps({"x":i+1}))])) for i in range(64)]

    def test_isolation(self):
        for limit in (None,0,4,32):
            idx = Lazy(self.model,limit)
            for _,body in self.frames:
                self.assertEqual(idx.encode(body),self.ref.encode(body))
                self.assertEqual(idx.decode(self.ref.encode(body)),body)
            stats = occupancy(idx)
            self.assertEqual(stats["records"],limit if limit is not None else 64)
            self.assertEqual(stats["hits"],0 if limit==0 else 64)
        self.assertEqual(self.model.a["0"].x,0)

    def test_stationary(self):
        oracle = one((self.ref,)*4,self.frames,"eager")
        for limit in (None,0,4,32):
            idx = tuple(Lazy(self.model,limit) for _ in range(4))
            snapshots = []
            for _ in range(3):
                one(idx,self.frames,"lazy",oracle)
                snapshots.append(order_state(idx))
            self.assertEqual(snapshots[0],snapshots[1])
            self.assertEqual(snapshots[1],snapshots[2])
            self.assertEqual(occupancy(idx[3])["misses"],64 if limit is None else 192)

    def test_reuse(self):
        idx = Lazy(self.model,2)
        for key in ("0","1","0","2"):
            idx.rows["a"][key]
        self.assertEqual(tuple(idx.cache),(("a","0"),("a","2")))
        self.assertEqual((idx.hits,idx.misses),(1,3))

    def test_new_record(self):
        idx = Lazy(self.model,2)
        raw = encoded([("a","new",json.dumps({"x":12}))])
        self.assertEqual(idx.decode(idx.encode(raw)),raw)
        self.assertEqual(occupancy(idx)["records"],0)
