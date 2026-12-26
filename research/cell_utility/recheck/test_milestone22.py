import json
from math import inf,nan
from pathlib import Path
from struct import pack,unpack
from unittest import TestCase
from .milestone22 import threshold

HERE = Path(__file__).parent


class Threshold(TestCase):
    def test_boundary(self):
        for sign in (0.,-0.):
            for flag in range(2):
                status,out = threshold(pack("<dddQQ",0.,1.,sign,flag,0),bytes(16))
                word,n = unpack("<QQ",out)
                self.assertEqual((status,word,n),(0,0x3ff0000000000000+flag,63))

    def test_guard(self):
        z = b"A"*16
        cases = ((nan,0.,0.,1,0,1),(1.,inf,0.,0,1021,1),(1.,0.,-1.,1,0,4),(1.,0.,1.,2,0,4),
                 (1.,0.,0.,0,1021,4),(2.,0.,0.,0,0,4),(0.,-1.25,0.,0,0,4),(0.,0.,1.25,0,0,4))
        for *args,s in cases:
            raw = pack("<dddQQ",*args)
            self.assertEqual(threshold(raw,z),(s,z))
            self.assertEqual(threshold(raw[:-1],z),(3,z))
            self.assertEqual(threshold(raw,z+b"0"),(3,z+b"0"))

    def test_report(self):
        report = json.loads((HERE/"milestone22.json").read_bytes())
        a,b = report["publications"]
        self.assertEqual(a["head"],b["previous"])
        self.assertEqual(a["paths"]+b["paths"]-len(report["replaced"]),117)
        t = report["threshold"]
        self.assertEqual(t["reported_observations_checked"],4*sum(t["status"].values()))
        self.assertEqual(t["buffer_checks"],480)
        self.assertEqual(t["artificial_predicates"],2541)
        c = report["cloud"]
        self.assertEqual(c["terminal"]+c["positive"],sum(c["by_tick"]))
        self.assertEqual((c["raw_rows_replayed"],report["adoptions"]),(0,0))
