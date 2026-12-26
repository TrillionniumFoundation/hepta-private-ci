from statistics import median
import unittest
from .receiver import (LOC,digest,expected,OUTPUT,cases,invalid)
from .stream import read
from .evidence import RULES,UNIT,CAP,LOCAL,wire,TASKS


class Receiver(unittest.TestCase):
    def test_sources(self):
        p=read(LOC,"parity.json")
        for name,want in p["source"].items():
            self.assertEqual(digest((LOC/name).read_bytes()),want)
        self.assertEqual(p["replayed"],256)
        self.assertEqual(len(cases()),p["constructed"])
        self.assertEqual(len(list(invalid())),p["invalid"])

    def test_final_balance_is_not_trigger(self):
        raw=wire([(1001,1)]+[(1,2)]*(TASKS-1))
        out=OUTPUT.unpack(expected(raw))
        self.assertEqual(out[:5],(1,1,0,0,1))
        self.assertEqual(out[5],0)
        flat=OUTPUT.unpack(expected(wire([(1,1)]*TASKS)))
        self.assertEqual(flat,(0,)*len(RULES)+(UNIT,)*9)
        high=OUTPUT.unpack(expected(wire([(9000,1)]*TASKS)))
        self.assertEqual(high,(1,1,8,1,1,CAP)+(LOCAL,)*8)

    def test_timings(self):
        for name in ("speed.json","speed_again.json"):
            t=read(LOC,name)
            for k,samples in t["ns_per_frame"].items():
                self.assertTrue(all(x>0 for x in samples))
                self.assertEqual(len(samples),10)
                self.assertEqual(median(samples),t["medians"][k])
