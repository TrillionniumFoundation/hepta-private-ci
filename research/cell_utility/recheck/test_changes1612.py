import json
import unittest
from .changes1612 import HERE, grid, queries


class Recount(unittest.TestCase):
    def test_grid(self):
        for s in range(2,26,2):
            counts = [[0,0,0] for _ in range(4)]
            for p in range(s+1):
                for x in range(-3*s,3*s+1):
                    def u(v):
                        return v*s - 5*max(x-v*s,0)
                    put = p*u(-1)+(s-p)*u(1)
                    call = p*u(1)+(s-p)*u(-1)
                    stop = s*u(0)
                    for k in range(4):
                        values = [stop,put if k&1 else stop,call if k&2 else stop]
                        counts[k][values.index(max(values))] += 1
            self.assertEqual(grid(s),counts)
        for bad in (True,1,0,3,-2,2.0):
            with self.assertRaises(ValueError):
                grid(bad)

    def test_pair(self):
        raw = b'p,legacy,0\nq,w0,7,0,3,7,1,3,199,299,999\nq,w3,7,0,3,7,1,3,98,199,999'
        self.assertEqual(queries(raw),(98/199,True,3,'legacy'))
        for bad in (raw.replace(b',98,',b',0,'),raw.replace(b',3,98,',b',2,98,'),raw[:-10]):
            with self.assertRaises(ValueError):
                queries(bad)

    def test_summary(self):
        r=json.loads((HERE/'changes1612.json').read_bytes())
        self.assertEqual(sum(i.get("read",0) for key in ("hepta","chain") for i in r[key].values()),882)
        self.assertEqual(r["terminal"]["q13"],grid(8192))
        self.assertEqual(sum(c["runs"] for c in r["confirmation"].values()),16)
        self.assertEqual(r["offsets"]["selection"]["offset_eta_original_train"]["J"],0)
