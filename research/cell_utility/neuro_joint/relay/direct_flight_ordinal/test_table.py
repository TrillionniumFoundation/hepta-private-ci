from itertools import combinations
from unittest import TestCase
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_windowcode.codec import pack
from .table import encode,unpack_small,Table,BASE,send,read


class Special(TestCase):
    def test_exact(self):
        keys = tuple(2+7*j for j in range(32))
        table = Table(keys)
        for n in (1,2):
            for slots in combinations(keys,n):
                for a,b in ((0,4095),(4096,4095),(3,65535),(65535,1),(16380,16384)):
                    values = {slots[0]:a,slots[-1]:b}
                    raw = encode(values,table)
                    self.assertEqual(raw,pack(values,keys))
                    self.assertEqual(unpack_small(raw,table),(values,len(raw)))
                    with self.assertRaises(ValueError):
                        unpack_small(raw[:-1],table)

    def test_fallback(self):
        keys = tuple(range(32))
        table = Table(keys)
        for count in range(33):
            full = {k:(1+3*k) for k in keys[-count:]} if count else {}
            for prefix in ((),((0,0,3,300,35,100),)):
                raw = send(1,EDGES,True,prefix,{},full,1<<383,table)
                self.assertEqual(read(1,EDGES,True,raw,table),(prefix,{},full,1<<383))
                with self.assertRaises(ValueError):
                    read(1,EDGES,True,raw+b"\x00",table)

    def test_noncanonical(self):
        table = Table(range(32))
        for raw in (bytes([BASE+2,0,0,1]),bytes([BASE+2,32,0,1]),
                    bytes([BASE+3,12,0,0,0,0,0]),bytes([BASE+3,10,0,0,0,0]),
                    bytes([BASE+3,9,255,0,0,0])):
            with self.assertRaises(ValueError):
                unpack_small(raw,table)
        for v in (-1,65536):
            with self.assertRaises(ValueError):
                encode({0:v},table)
        with self.assertRaises(ValueError):
            Table(range(33))
