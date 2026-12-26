import json
from fractions import Fraction as F
from unittest import TestCase
from .run import HERE,BASIS,lock,digest
from .codec import reached,counts,margin,receive,pack,confirm


class Proof(TestCase):
    def test_ledger(self):
        data = json.loads((HERE/"results.json").read_bytes())
        base = json.loads((BASIS/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["prior"],digest(base))
        for index,record in base["tables"].items():
            outcomes = data["charges"][index]
            profile = data["proof"][str(record["deployments"])]
            for mode,results in outcomes.items():
                strat = record["strategies"]["latch" if mode=="latch" else "bp"]
                charge = 2*sum(1 if n<=128 else 2 for n in profile["coverage"][mode])
                self.assertEqual(charge,profile["charges"][mode]["opening"])
                for law,net in results.items():
                    for raw,window in zip(net,strat[law]["net"],strict=True):
                        self.assertEqual(F(raw)+charge,F(window)+F(record["gate_net"]))

    def test_full_and_open_ended(self):
        ordinary = {(0,0)}
        forever = {1}
        for j in range(128):
            values = sorted(ordinary)
            m = sorted(forever)
            self.assertEqual(ordinary,set(counts(j)))
            self.assertEqual(m,list(reached(j)))
            following = set(ordinary)
            for i,(s,f) in enumerate(values):
                for e in range(2):
                    pkt = pack(i,e,len(values))
                    index,bit = receive(pkt,len(values))
                    confirm(pkt,pack(index,bit,len(values)))
                    self.assertEqual(values[index],(s,f))
                    self.assertEqual(bit,e)
                positive = 15*(3+s)>11*(4+s+f)
                self.assertEqual(positive,bool(margin(s,f)))
                if positive:
                    following.update(((s+1,f),(s,f+1)))
            other = set(forever)
            for i,source in enumerate(m):
                for e in range(2):
                    pkt = pack(i,e,len(m))
                    index,bit = receive(pkt,len(m))
                    confirm(pkt,pack(index,bit,len(m)))
                    self.assertEqual(m[index],source)
                    self.assertEqual(bit,e)
                    if e and source:
                        other.update((source+4,max(0,source-11)))
            self.assertEqual(other,{margin(*v) for v in following})
            ordinary,forever = following,other
