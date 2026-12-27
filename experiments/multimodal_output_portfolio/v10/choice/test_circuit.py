import unittest
import numpy as np
from circuit import archive,paths,pack,decode,Request,ROOT,source,N,json
from sharing import BITS
from continuum import law,tables,coefficients,enclose


class Circuit(unittest.TestCase):
    def test_bytes(self):
        record=json.loads((ROOT/"circuit_results.json").read_text())
        self.assertEqual(source(archive()),(ROOT/"portfolio.hia").read_bytes())
        self.assertEqual([[m for m,_ in paths(r)] for r in archive()],record["masses"])
        self.assertEqual(record["segments"],16)
        self.assertEqual(len({pack(decode(i)) for i in range(256)}),256)

    def test_signal_paths(self):
        for i,r in enumerate(archive()):
            start=0
            for m,table in paths(r):
                def fn(context,ticket,h):
                    self.assertEqual(context,i)
                    self.assertEqual(ticket,start)
                    return table[h+1]
                req=Request(i,start)
                for j,row in enumerate(BITS):
                    self.assertEqual(pack(req.second(fn,row.tolist())),table[j+1])
                start+=m
            self.assertEqual(start,N)
        with self.assertRaises(ValueError):
            Request(-1,0)
        with self.assertRaises(ValueError):
            Request(0,N)
        with self.assertRaises(ValueError):
            Request(1,0).second(lambda *x:0,[0,0,1,7])

    def test_fixed_point_bound(self):
        p,w=law()
        _,loss=tables(w)
        for r,prior,t in zip(archive(),p,loss,strict=True):
            support=r["active"]["support"]
            mass=paths(r)
            rounded=[[i,h,m/N] for (i,h,_),(m,_) in zip(support,mass,strict=True)]
            total=sum(abs(a[-1]-b[-1]) for a,b in zip(support,rounded,strict=True))
            self.assertLess(total,len(mass)/N+1.e-14)
            upper=enclose(coefficients(prior,t),rounded)[1]
            self.assertLess(upper-r["bracket"][0],5.e-6)


if __name__=="__main__":
    unittest.main()
