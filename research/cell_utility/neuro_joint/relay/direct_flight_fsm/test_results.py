import json
from fractions import Fraction as F
from unittest import TestCase
from .run import HERE,BASIS,lock,digest
from .automaton import separate
from .wire import decode_bank


class Check(TestCase):
    def test_archive(self):
        old = json.loads((BASIS/"results.json").read_bytes())
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual((data["source"],data["prior"],data["index"]),(lock(),digest(old),old["index"]))
        self.assertEqual(set(data["tables"]),set(old["tables"]))
        for token,solutions in data["tables"].items():
            for key,sol in solutions.items():
                for bank in (sol["bank"],*sol["selected"]):
                    payload = bytes.fromhex(bank["frame"])
                    states,roots,echo = decode_bank(payload,key=="paid",len(bank["roots"]))
                    self.assertEqual(roots,tuple(bank["roots"]))
                    self.assertEqual(len(states),bank["states"])
                    self.assertEqual(echo.hex(),bank["ack"])
                    self.assertEqual(len(payload)+len(echo),bank["cold"])
                    self.assertEqual({str(k):v for k,v in separate(states,key=="paid").items()},
                                     bank["distinguish"])
                ref = old["tables"][token]["transfer"][key]["targets"]
                for target,row in sol["targets"].items():
                    self.assertEqual(row["delta"],ref[target]["delta"])
                    self.assertEqual(sol["original"],ref[target]["costs"]["cold_bank"])

    def test_break_even(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for solutions in data["tables"].values():
            for key,sol in solutions.items():
                for target,row in sol["targets"].items():
                    for label,(cost,recurring) in row["charges"].items():
                        gain = F(row["delta"])-F(recurring)
                        span = row["wins"][label]
                        if span:
                            low,high = span
                            self.assertIsNone(high)
                            self.assertTrue((low-1)*gain<=F(cost)<low*gain)
                        else:
                            self.assertLessEqual(gain,0)
                    for label,entry in row["paid_vs_hidden"].items():
                        a = solutions["hidden"]["targets"][target]
                        span = entry["span"]
                        for t in [1,10**9]+[v+i for v in span if v for i in (-1,0,1) if v+i>0]:
                            def net(r):
                                c,q = r["charges"][label]
                                return t*(F(r["delta"])-F(q))-F(c)
                            wins = bool(span and t>=span[0] and (span[1] is None or t<=span[1]))
                            self.assertEqual(net(row)>net(a),wins)
