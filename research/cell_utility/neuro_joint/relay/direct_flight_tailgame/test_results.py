from fractions import Fraction as F
import json
from unittest import TestCase
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_uniform.tree import make
from ..direct_flight_fsm.wire import decode_bank
from ..direct_flight_fsm.automaton import expand
from .solver import certify,pair,best,cost,OFFSET
from .run import HERE,BASIS,lock,digest


class Witness(TestCase):
    def test_archive(self):
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual((result["source"],result["prior"]),(lock(),digest(json.loads((BASIS/"results.json").read_bytes()))))
        profiles = tuple(tuple(q) for q in result["active"])
        for key,data in result["prices"].items():
            adaptive = key=="adaptive"
            law = tuple(map(F,data["law"]))
            weights = tuple(map(F,data["weights"]))
            self.assertTrue(sum(law)==sum(weights)==1 and min(law)>=0 and min(weights)>0)
            oracle = tuple(int(x,16) for x in data["oracle"])
            bound = OFFSET-dot(law,cost(profiles,oracle))
            if adaptive:
                self.assertEqual(best(profiles,[make(q[:4],False) for q in profiles],law),oracle)
            else:
                self.assertEqual(max(OFFSET-dot(law,cost(profiles,pair(i,6))) for i in range(16)),bound)
            self.assertEqual(bound,F(data["upper"]))
            bank = data["bank"]
            rows,roots,reply = decode_bank(bytes.fromhex(bank["frame"]),False,len(weights))
            self.assertEqual(reply.hex(),bank["ack"])
            scores = certify(profiles,expand(6,False,rows,roots),weights)
            self.assertEqual(scores,tuple(map(F,data["realized"])))
            self.assertEqual(min(scores),F(data["lower"]))
            self.assertEqual(min(scores),dot(law,scores))
            self.assertLessEqual(min(scores),bound)

    def test_pseudo(self):
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertLessEqual(F(result["prices"]["adaptive"]["fake_floor"]),F(result["prices"]["blind"]["upper"]))
        for key,data in result["prices"].items():
            for row in data["targets"].values():
                self.assertEqual(row["synthetic_net"][0],row["real_net"][0])
                self.assertEqual(row["synthetic_attempts"],row["real_attempts"][0])
                if key=="blind":
                    self.assertEqual(row["more"]+row["fewer"],0)
                    self.assertEqual(row["real_net"],row["synthetic_net"])
