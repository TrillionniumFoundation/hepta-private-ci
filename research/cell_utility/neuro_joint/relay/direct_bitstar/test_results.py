from collections import Counter
from hashlib import sha256
import json
from math import comb
from unittest import TestCase

from ..direct_projection.rectangles import REPEATS
from ..direct_shards.wire import N
from ..direct_process.protocol import BILL
from .lock import HERE
from .protocol import ARMS,CLOCK,STATE


def read(path):
    return json.loads((HERE/path).read_text())


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_binding(self):
        source = read("source.json")
        self.assertEqual(self.data["source"],source)
        for name,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/name).read_bytes()).hexdigest())
        self.assertEqual(self.data["versions"],12*8*4*len(ARMS)*(REPEATS+1))
        self.assertEqual(self.data["repeats"],REPEATS)
        self.assertEqual(self.data["handshake"],dict(launch=160,shutdown=320))
        self.assertEqual(self.data["arms"],[list(v) for v in ARMS])
        self.assertEqual(len(self.data["panels"]),12)

    def check_case(self,start,mode,case,old):
        seen,contact = set(),set()
        officer,incident = Counter(),Counter()
        role,balance,common = start,0,0
        past = []
        pending = None
        self.assertEqual(len(case["ledger"]),4)
        for t,v in enumerate(case["ledger"]):
            root,nxt,c,fee,x,y,low = v
            self.assertEqual(root,role)
            costs = old["waves"][t]["bills"]["prefix"]["python"]
            self.assertEqual(costs[root],[c,fee,0])
            margins = [p-q for p,q,r in costs]
            if pending is not None:
                other,headroom = pending
                past.append([headroom,margins[root]-margins[other]])
            self.assertEqual(low,min(r[0] for r in costs)-max(r[1] for r in costs))
            self.assertEqual(x,balance+c-fee)
            self.assertEqual(y,common+low)
            self.assertTrue(x>=y>=0)
            seen.add(root)
            balance,common = x,y
            officer[root] += fee
            incident[root] += fee
            if mode=="fixed" or t==3:
                self.assertEqual(root,nxt)
            else:
                pool = [(root+i)%8 for i in range(1,8) if (root+i)%8 not in seen]
                best = max(pool,key=lambda k:margins[k])
                self.assertEqual(nxt,best if mode=="price" else pool[0])
                if mode=="price":
                    pending = pool[0],margins[nxt]-margins[pool[0]]
            role = nxt
            for i,frames in enumerate(old["waves"][t]["frames"]["prefix"]):
                if i!=root:
                    incident[i] += frames[-1][0]+284
                    contact.add(tuple(sorted((i,root))))
        self.assertEqual(case["margins"],past)
        self.assertEqual(case["pairs"],28-comb(8-len(seen),2))
        self.assertEqual(case["pairs"],len(contact))
        self.assertEqual(case["incident"],max(incident.values()))
        self.assertEqual(case["officer"],max(officer.values()))
        self.assertEqual(sum(incident.values()),2*sum(officer.values()))
        f = case["frames"]
        self.assertEqual(f["training"],sum(officer.values()))
        self.assertEqual(f["training"],sum(case["bill"].values()))
        self.assertEqual(f["configuration"],64)
        self.assertEqual(f["initial"],8)
        self.assertEqual(f["confirmation"],84)
        self.assertEqual(f["audit"],4*(8*(40+CLOCK.size+STATE.size+16*N)+14*BILL.size))
        self.assertEqual(sum(f.values()),2*f["total"])
        self.assertEqual(case["bill"]["final"],4*7*52)
        self.assertEqual(case["bill"]["ack"],4*7*21)
        self.assertEqual(case["usage"]["forward"],32)
        self.assertEqual(case["usage"]["backward"],32)
        self.assertFalse(case["usage"]["forward_fallback"] or case["usage"]["backward_fallback"])
        self.assertEqual(len(bytes.fromhex(case["digest"])),32)

    def test_account(self):
        baseline = read("../direct_bitpack/results.json")["panels"]
        fixed = read("../direct_schur/results.json")["panels"]
        self.assertEqual(set(self.data["panels"]),set(baseline))
        for k,paths in self.data["panels"].items():
            self.assertEqual(len(paths),8)
            for i,results in enumerate(paths):
                self.assertEqual(set(results),{"fixed","cycle","price"})
                for mode,case in results.items():
                    self.check_case(i,mode,case,baseline[k])
                for subset in ("later","all"):
                    self.assertEqual(results["fixed"][subset],
                                     fixed[k]["natural"][i]["methods"]["guard"][subset])

    def test_timing(self):
        for name in ("timing.json","timing_repeat.json"):
            data = read(name)
            self.assertEqual(set(data["panels"]),set(self.data["panels"]))
            for p in data["panels"].values():
                self.assertEqual(len(p["starts"]),8)
                for cases in p["starts"]:
                    self.assertEqual(set(cases),{"_".join(v) for v in ARMS})
                    for rows in cases.values():
                        self.assertEqual(len(rows),REPEATS)
                        for row in rows:
                            cl,w = row["client"],row["workers"]
                            self.assertEqual(cl["confirmed"],cl["predictions"]+cl["update"])
                            self.assertEqual(cl["total"],cl["confirmed"]+cl["audit"]+cl["validate"])
                            self.assertEqual(w["cpu"],sum(w["owner"+str(i)] for i in range(8)))
                            self.assertTrue(0<w["price_cpu"]<=w["cpu"])
