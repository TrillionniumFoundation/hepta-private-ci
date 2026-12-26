from fractions import Fraction as F
from unittest import TestCase
import json
from .run import HERE,BASE,lock,digest,ROLES,KEYS
from .game import LAWS,dot,subtract,mix
from .wire import receive
from .report import economic,METHODS


class Replay(TestCase):
    def test_source(self):
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["prior"],digest(json.loads((BASE/"results.json").read_bytes())))
        self.assertEqual(result["laws"],list(LAWS))

    def test_bank(self):
        result = json.loads((HERE/"results.json").read_bytes())
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for cut,row in result[role][key][view].items():
                        cert = row["certificate"]
                        prior = tuple(map(F,cert["law"]))
                        opt = tuple(map(F,cert["opt"]))
                        values,weights,price = [],[],[]
                        self.assertEqual(sum(prior),1)
                        self.assertGreaterEqual(min(prior),0)
                        for i,r in enumerate(cert["support"]):
                            values.append(list(map(F,r["gain"])))
                            weights.append(F(r["probability"]))
                            self.assertEqual(dot(subtract(opt,values[-1]),prior),F(cert["regret"]))
                            payload = bytes.fromhex(r["route"])
                            route,ack = receive(payload,view=="clock",1+i)
                            price.append(len(payload)+len(ack))
                        self.assertEqual(sum(weights),1)
                        self.assertGreater(min(weights),0)
                        self.assertLessEqual(len(weights),4)
                        gain = mix(values,weights)
                        self.assertEqual(gain,tuple(map(F,row["fit"]["robust"][0])))
                        self.assertEqual(max(subtract(opt,gain)),F(cert["regret"]))
                        m = economic(row["fit"],"fit","robust")
                        self.assertEqual(m["selected"],16*dot(weights,price))
                        self.assertEqual(m["bank"],sum(price))

    def test_gain(self):
        result = json.loads((HERE/"results.json").read_bytes())
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for cut,row in result[role][key][view].items():
                        for mode in ("fit","held","old"):
                            for method in METHODS:
                                *counters,sync = row[mode][method]
                                self.assertEqual(F(sync[1]),9*F(sync[0]))
                                for law,columns in enumerate(zip(*counters,strict=True)):
                                    g,a,f,neg,s,r,t,w,k,h = map(F,columns)
                                    self.assertEqual(g,s-r-t-w)
                                    self.assertEqual(r,2*a)
                                    self.assertEqual(t,a)
                                    self.assertEqual(w,8*a)
                                    self.assertGreaterEqual(h,k)
                                    self.assertLessEqual(f,neg)
                                    self.assertLessEqual(neg,a)
