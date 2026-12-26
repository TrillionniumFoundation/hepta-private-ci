from hashlib import sha256
from unittest import TestCase

from ..direct_bitstar.protocol import CLOCK as PRIOR
from ..direct_projection.rectangles import REPEATS
from .protocol import ARMS,CLOCK
from .report import HERE,profile,read


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_binding(self):
        source = self.data["source"]
        self.assertEqual(source,read("source.json"))
        for k,v in source["code"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(self.data["repeats"],REPEATS)
        self.assertEqual(self.data["versions"],12*8*4*len(ARMS)*(REPEATS+1))
        self.assertEqual(self.data["arms"],[list(v) for v in ARMS])
        self.assertEqual(self.data["handshake"],dict(launch=160,shutdown=320))
        self.assertEqual(len(self.data["panels"]),12)

    def test_account(self):
        control = read("../direct_bitstar/results.json")["panels"]
        pin = read("../direct_pin/results.json")["panels"]
        for name,group in self.data["panels"].items():
            self.assertEqual(len(group),8)
            for first,result in enumerate(group):
                raw = control[name][first]["cycle"]
                baseline = pin[name][first]["cycle"]["paths"]
                self.assertEqual(set(result),{"raw","absolute","held","drop"})
                for mode,c in result.items():
                    self.assertEqual(c["original"],raw["digest"])
                    if mode=="raw":
                        self.assertEqual(c["digest"],raw["digest"])
                        self.assertEqual(c["bill"],raw["bill"])
                        self.assertEqual(c["peak"],raw["incident"])
                    self.assertEqual(c["usage"],raw["usage"])
                    self.assertEqual(len(c["ledger"]),4)
                    balance = training = 0
                    for i,(v,orig) in enumerate(zip(c["ledger"],raw["ledger"],strict=True)):
                        root,credit,fee,nominal,cost,stored,flags,used = v
                        self.assertEqual([root,credit,fee,nominal],[orig[k] for k in (0,2,3,4)])
                        if mode=="raw":
                            self.assertEqual((flags,used,cost),(0,0,fee))
                        else:
                            policy = "absolute" if mode=="absolute" else "held"
                            loss = "before" if mode=="drop" else "normal"
                            compare = baseline[loss][policy]["waves"][i]
                            self.assertEqual([flags,used,cost],[compare[k] for k in (1,4,11)])
                            self.assertLessEqual(cost+21,fee)
                        balance += credit-cost
                        self.assertGreaterEqual(balance,nominal)
                        self.assertEqual(balance,stored)
                        training += cost
                    self.assertEqual(training,sum(c["bill"].values()))
                    self.assertEqual(training,c["frames"]["training"])
                    for k,v in raw["frames"].items():
                        if k=="training":
                            continue
                        expected = v+32*(CLOCK.size-PRIOR.size) if k in ("audit","total") else v
                        if k=="total":
                            expected += training-raw["frames"]["training"]
                        self.assertEqual(c["frames"][k],expected)

    def test_clock(self):
        for t in ("timing.json","timing_repeat.json"):
            c = read(t)
            self.assertEqual(c["keys"],list(self.data["panels"]))
            self.assertEqual(set(c["metrics"]),{"_".join(x) for x in ARMS})
            self.assertEqual(len(bytes.fromhex(c["source_sha256"])),32)
            for k in c["metrics"]:
                values = profile(c,k)
                self.assertEqual(len(values),96)
                for v in values:
                    self.assertTrue(0<v["host_confirmed"]<=v["host_total"])
                    self.assertTrue(0<v["lexical_cpu"]<=v["cpu"]<=v["cpu_both"])
                    self.assertTrue(0<v["price_cpu"]<=v["cpu"])
                    self.assertTrue(0<v["owner_peak"]<=v["cpu"])
