from fractions import Fraction as F
import json
from unittest import TestCase
from .run import HERE,BASIS,digest,lock
from .tree import alternatives,concealed,revealed,best
from .matrix import dot
from .game import mix,consume,confirm,replay


class Witness(TestCase):
    def test_certificate(self):
        data = json.loads((HERE/"results.json").read_bytes())
        prior = json.loads((BASIS/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["prior"],digest(prior))
        for token,row in data["tables"].items():
            self.assertEqual(token,digest(row))
            k,y = row["slots"],tuple(row["issued"])
            laws = alternatives(k)
            for key,clock,build in (("hidden",False,concealed),("revealed",True,revealed)):
                entry = row[key]
                self.assertEqual(entry["upper"],entry["lower"])
                value = F(entry["upper"])
                weights = list(map(F,entry["weights"]))
                prior = tuple(map(F,entry["prior"]))
                self.assertTrue(sum(prior)==sum(weights)==1 and min(weights)>0 and min(prior)>=0)
                charge = 0
                actions = []
                for i,payload in enumerate(entry["policies"],1):
                    wire = bytes.fromhex(payload)
                    bits,echo = consume(wire,k,clock,i)
                    confirm(i,echo)
                    charge += len(wire)+len(echo)
                    action = replay(y,clock,bits)[0]
                    actions.append(action)
                    self.assertEqual(dot(prior,action),value)
                self.assertEqual(entry["cold"],charge)
                returns = mix(actions,weights)
                self.assertEqual(max(returns),value)
                self.assertTrue(all(z==value for z,a in zip(returns,prior,strict=True) if a))
                witness,bits = best(build(y,laws),prior,k,clock)
                self.assertEqual(dot(witness,prior),value)
                self.assertEqual(consume(bytes.fromhex(entry["witness"]),k,clock,0)[0],bits)
                self.assertEqual(witness,replay(y,clock,bits)[0])
            self.assertLessEqual(F(row["revealed"]["upper"]),F(row["hidden"]["lower"]))
