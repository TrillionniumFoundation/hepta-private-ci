from itertools import product
import random
from unittest import TestCase
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_hint.history import price,index
from ..direct_flight_half.test_half import A,B,D,EDGES
from ..direct_flight_mesh.test_mesh import fixture
from ..direct_flight_mesh.workers import launch
from ..direct_flight_mesh.audit import verify
from .search import MODES,Calendar,Search,staircase
from .replay import trial


class Frontier(TestCase):
    def test_barriers(self):
        work = fixture()
        for key in ("gate","rolling2","learn2"):
            prior = verify(launch(work,key,False)[0])
            self.assertEqual(trial(work,key,False,prior,{}),trial(work,key,True,prior,{}))

    def test_stamp(self):
        for mode in MODES:
            f = Search(mode,EDGES)
            c = Cell({(0,1):0})
            c.add([B])
            f.close(0,c)
            c = Cell({(0,1):0})
            c.add([A,D])
            row = f.find(c,set(),{})
            self.assertEqual(row,((0,0,3,300,35,100),))
            self.assertFalse(f.find(c,set(row),{}))
            self.assertFalse(f.find(c,set(),{0:99}))
            self.assertEqual(f.find(c,set(),{0:100}),row)
            c.add([(*D[:5],120,160)])
            self.assertEqual(f.find(c,set(row),{}),((0,0,3,300,35,120),))
            c.add([(*A[:5],34,80)])
            self.assertEqual(f.find(c,set(row),{}),((0,0,3,300,34,120),))
            f.close(1,c)
            self.assertFalse(f.cache)

    def test_exact_bounds(self):
        self.assertEqual(staircase([(1,2),(1,1),(2,3),(2,5),(3,0)]),[(1,1),(3,0)])
        c = Cell({(0,1):0})
        c.add([(*A[:4],7,35,80),(*B[:4],7,60,90)])
        calendar = Calendar()
        calendar.close(0,c)
        for k,side,time,amount,d in product(range(3),range(2),
                                           (299,300,301,2999,3000,3001),
                                           (0,35,60),(95,96,101,200,300,65535)):
            piece = side,3,time,amount
            expected = price((k,*piece,d),EDGES,index(c.legs))<INF
            self.assertEqual(calendar.can(k,(0,1),piece,d),expected)

    def test_random_calendar(self):
        rng = random.Random(81426)
        edges = dict(enumerate((a,b) for a in range(5) for b in range(5) if a!=b))
        roster = {v:k for k,v in edges.items()}
        modes = [Search(m,edges) for m in MODES]
        for day in range(6):
            c = Cell(roster)
            known = set()
            for _ in range(11):
                records = []
                for _ in range(12):
                    u,v = rng.sample(range(5),2)
                    a,b = sorted(rng.sample(range(1,86400),2))
                    records.append((u,v,a,b,rng.randrange(1,8),rng.randrange(200),rng.randrange(400)))
                c.add(records)
                public = {rng.randrange(60):rng.randrange(400) for _ in range(20)}
                outcomes = [s.find(c,known,public) for s in modes]
                self.assertEqual(outcomes[1:],[outcomes[0]]*2)
                known.update(outcomes[0])
                self.assertEqual(len({s.stats["available"] for s in modes}),1)
            for s in modes:
                s.close(day,c)
