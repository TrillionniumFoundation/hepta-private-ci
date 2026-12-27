from fractions import Fraction as F
import itertools
import json
import os
from pathlib import Path
import unittest

import calc_wire as w


class Bound(unittest.TestCase):
    def test_collision_bound(self):
        sets = [frozenset(row) for n in range(1,7) for row in itertools.combinations("abcdef",n)]
        for bins in (1,3,8):
            for a in sets:
                for b in sets:
                    upper = w.upper(len(a),w.occupy(a,bins),len(b),w.occupy(b,bins))
                    self.assertLessEqual(F(len(a & b),len(a | b)),upper)
                    self.assertLessEqual(upper,1)

    def test_reject(self):
        c = w.Catalog(64,0)
        r = w.s.Unit(0,0,frozenset(["abc"]),2,())
        raw = w.update([r],64)
        for bad in (raw+raw,raw[1:]):
            with self.assertRaises(ValueError):
                c.add(1,bad)
        self.assertFalse(c.rows)
        c.add(1,raw)
        with self.assertRaises(ValueError):
            c.add(1,raw)
        with self.assertRaises(ValueError):
            w.Catalog(64,3).add(1,raw)

    def test_tie(self):
        f = w.p.features("2 apples 3")
        refs = [w.Catalog(64,k) for k in range(4)]
        units = [w.s.Unit(k,k,f.terms,2,()) for k in range(4)]
        for k,c in enumerate(refs):
            c.add(1,w.update([units[k]],64))
        def query(k):
            return (F(1),-k),units[k]
        r,c = w.route(3,refs,(1,1,units[3]),f,query)
        self.assertEqual((r.index,c),(0,[0]))
        r,c = w.route(0,refs,(1,1,units[0]),f,query)
        self.assertEqual((r.index,c),(0,[]))

    def test_socket(self):
        f = w.p.features("2 apples 3")
        rec = w.s.Unit(1,1,f.terms,2,(("+",("x",0),("x",1)),))
        with w.channel(1,1024) as (sock,pid):
            self.assertNotEqual(pid,os.getpid())
            w.send(sock,bytes([76,1,1])+w.p.canonical([w.row(rec)]).encode())
            self.assertEqual(w.receive(sock),bytes([76,1,1]))
            w.send(sock,bytes([85,1,0]))
            self.assertEqual(w.receive(sock)[3:],w.update([rec],1024))
            w.send(sock,w.packet(1,0,f))
            key,student = w.decode(w.receive(sock)[3:],f,1,1)
            self.assertEqual(key,(1,-1))
            self.assertEqual(w.s.predict(student,f.values)[-1],"5")


    def test_receipts(self):
        result = json.loads((w.p.HERE/"calc_wire.json").read_bytes())
        self.assertTrue(result["passed"])
        self.assertFalse(result["private"] or result["production"])
        for mode,d in result["modes"].items():
            x = d["traffic"]
            self.assertEqual(d["actual"],sum(x.get(z,0) for z in ("offer_tx","offer_rx","catalog_rx","catalog_tx")))
            self.assertEqual(d["short"],d["actual"]-x["offer_tx"]+x["short_tx"])
            self.assertEqual(d["deflated"],d["actual"]-x["offer_tx"]+x["deflated_tx"])
            self.assertEqual((d["primary"],d["withdrawal"],d["cold"]),(1318,3954,165))
            self.assertEqual(d["queries"],sum(map(sum,d["edges"])))
            self.assertEqual(d["queries"],sum(i*n for i,n in enumerate(d["fanout"])))
            self.assertEqual(sum(d["fanout"]),1318)
            self.assertEqual(x.get("catalog_count",0),0 if mode=="all" else 84)
            if mode.isdigit():
                self.assertEqual(x["catalog_rx"],84*3+396*3*(5+int(mode)//8))
        self.assertEqual(result["modes"]["1024"]["actual"],1838228)
        self.assertEqual(result["modes"]["all"]["queries"],3*(1318-165))


if __name__=="__main__":
    unittest.main()
