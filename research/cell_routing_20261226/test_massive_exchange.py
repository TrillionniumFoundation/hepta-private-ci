"""Verify physical receipts against public local records. Exercise native arithmetic when available."""
import json
from pathlib import Path
import os
import unittest

from collect_kernel import Kernel
from massive_exchange import review,setup
from massive_peer import (LENGTH,assignment,body,check,decode,encode,examine,local,public_rows,stats)


class Exchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nodes = {k:setup(k) for k in "me"}

    def test_counts(self):
        for k,parts in self.nodes.items():
            self.assertEqual(sum(len(v["rows"]) for v in parts),114)
            for part in parts:
                rank,scope,rows = assignment(part,k)
                sent,sizes = encode(rank,k,scope,rows)
                self.assertEqual([len(public_rows(rows)),LENGTH],[sizes[3],len(sent)])
                n,v = decode(sent,rank,k,scope)
                self.assertEqual([n,v],[len(rows),stats(rows)])

    def test_binding(self):
        rank,scope,rows = assignment(self.nodes["m"][0],"m")
        msg,_ = encode(rank,"m",scope,rows)
        for args in ((msg,1,"m",scope),(msg,0,"e",scope),(msg[:-1],0,"m",scope),
                     (msg,0,"m","0"*64),(msg[:-1]+bytes([msg[-1]^1]),0,"m",scope)):
            with self.assertRaises(ValueError):
                decode(*args)
        with self.assertRaises(ValueError):
            public_rows(rows+rows[:1])
        v = stats(rows)
        v[2080]+=1
        with self.assertRaises(ValueError):
            check(v,len(rows))

    def test_observation(self):
        for k,parts in self.nodes.items():
            root = Path(__file__).resolve().parent
            runs = json.loads((root/f"massive_{k}_stations.json").read_bytes())
            traffic = json.loads((root/f"massive_{k}_traffic.json").read_bytes())
            sent = [{k:local(v,k)} for v in parts]
            self.assertEqual(traffic,review(k,sent,runs))
            runs[0][k]["withdrawals"][3][1]+=1
            with self.assertRaises(ValueError):
                review(k,sent,runs)

    @unittest.skipUnless(os.getenv("COLLECT_LIB"),"set COLLECT_LIB to the verified HIA library directory")
    def test_hia(self):
        lib = Kernel(os.environ["COLLECT_LIB"])
        for k,parts in self.nodes.items():
            packets = [encode(i,k,scope,rows)[0] for i,scope,rows in (assignment(r,k) for r in parts)]
            runs = json.loads(Path(__file__).with_name(f"massive_{k}_stations.json").read_bytes())
            for i,row in enumerate(parts):
                actual = json.loads(body(examine(row,k,packets,lib)))
                expect = runs[i][k]
                actual.pop("time_ns")
                expect.pop("time_ns")
                self.assertEqual(actual,expect)


if __name__=="__main__":
    unittest.main()
