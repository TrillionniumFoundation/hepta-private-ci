from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import A,B,EDGES
from .bank import Observation,WIDTH,encode,decode,Ranking,History


class Bitmap(TestCase):
    def test_wire(self):
        for mode in (False,True):
            for slots in (set(),{WIDTH-1,7},set(range(WIDTH))):
                raw = encode(0,slots,mode)
                self.assertEqual(decode(0,raw,mode),(slots,b"\x00"))
                for bad in (raw[:-1],raw+b"\x00",bytes([12])+raw[1:]):
                    with self.assertRaises(ValueError):
                        decode(0,bad,mode)
        with self.assertRaises(ValueError):
            decode(0,encode(0,set(),True)[:-1]+b"\xf0",True)
        with self.assertRaises(ValueError):
            decode(0,b"\x00\x00\x02\x00\x01\x00\x01",False)
        with self.assertRaises(ValueError):
            decode(0,b"\x00\x00\x01\xff\xff",False)

    def test_observe(self):
        cells = [SimpleNamespace(legs=set()) for _ in range(8)]
        cells[1].legs.add(A)
        cells[2].legs.add(B)
        state = Observation(EDGES)
        row = (0,0,3,300,35,100)
        state.inspect(0,1,0,row)
        state.close(0,cells)
        state.inspect(1,1,0,row)
        self.assertEqual(state.report()["primary_exact"],[2,0,0,0,0,0,0,0])
        self.assertEqual(state.report()["all_exact"],[2,2,2,2,1,1,0,1])
        self.assertEqual(state.wire["bitmap"],7*145)
        self.assertEqual(state.wire["list"],7*4+2*2)

    def test_clock(self):
        data = History()
        selector = Ranking(data,EDGES,"exact")
        selector.plan(0)
        self.assertEqual(selector[0],(0,False,True))
        data.update(1,(0,3,0))
        data.update(2,(3,1,0))
        self.assertEqual(selector[0],(0,False,True))
        selector.plan(1)
        self.assertEqual(selector[0],(5,True,True))
        self.assertEqual(selector[1],(1,False,True))
        with self.assertRaises(ValueError):
            selector.plan(3)
