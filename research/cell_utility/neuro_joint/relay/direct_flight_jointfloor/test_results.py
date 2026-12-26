from fractions import Fraction as F
import json
from unittest import TestCase
from .run import HERE,BASIS,UNIFORM,lock,digest
from .policy import recover,frame,compile_policy
from .game import WEIGHTS,BOUND
from ..direct_flight_uniform.solve import mix


class Records(TestCase):
    def test_witness(self):
        data = json.loads((HERE/"results.json").read_bytes())
        parent = json.loads((BASIS/"results.json").read_bytes())
        core = json.loads((UNIFORM/"results.json").read_bytes())
        self.assertEqual((data["source"],data["prior"]),(lock(),digest(parent)))
        proposal = data["design"]
        rows,receipt = recover(bytes.fromhex(proposal["definition"]))
        self.assertEqual(frame(rows).hex(),proposal["definition"])
        self.assertEqual(receipt.hex(),proposal["ack"])
        self.assertEqual(rows,tuple(tuple(r) for r in proposal["chosen"]))
        codes = tuple(compile_policy(rows,i) for i in (0,1))
        active = []
        for target,line in data["targets"].items():
            audit = core["tables"][target]
            q = tuple(audit["terms"])
            cost = F(q[4],2)-11*q[1]
            reference = min(map(F,audit["controls"].values()))
            r,g,attempts = mix(q[:4],False,codes,WEIGHTS)
            self.assertEqual(r,tuple(map(F,line["regrets"])))
            self.assertEqual(attempts,tuple(map(F,line["asks"])))
            self.assertEqual(tuple(v+cost for v in g),tuple(map(F,line["full"])))
            score = min(cost+min(g),reference-max(r))
            self.assertEqual(score,F(line["goals"]["joint"]))
            self.assertEqual(score,F(line["joint_risk"]["grid"]["0"]))
            if q[2]:
                active.append(score)
            else:
                self.assertEqual(score,0)
        self.assertEqual(min(active),F(data["common_margin"]))
        self.assertLessEqual(min(active),BOUND)

    def test_counts(self):
        data = json.loads((HERE/"results.json").read_bytes())
        spec = data["design"]
        self.assertEqual(spec["schedules"]["pairs"]["examined"],1024)
        self.assertEqual(spec["schedules"]["fixed"]["examined"],64)
        self.assertEqual(spec["machines"]["2"]["examined"],8)
        self.assertEqual(spec["machines"]["3"]["examined"],324)
        for line in data["targets"].values():
            for labels in line["charges"].values():
                for tariff in labels.values():
                    n = tariff["uses"]
                    r = F(tariff["warm"])
                    if n:
                        self.assertTrue((n-1)*r<=spec["cold"]<n*r)
                    else:
                        self.assertLessEqual(r,0)
