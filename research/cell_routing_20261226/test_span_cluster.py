"""Bind the physical stages to the verified inputs, group ownership and SDK outcomes."""
import json
from pathlib import Path
import unittest

from collect_audit import combined
from collect_peer import members
from collect_stats import ORDER,digest
from span_inputs import fixtures
from span_study import pack

HERE = Path(__file__).resolve().parent


def doc(name):
    return json.loads((HERE/("span_"+name+".json")).read_bytes())


class Physical(unittest.TestCase):
    def test_endpoints(self):
        records = sum((doc(k) for k in ("solo","pair","global")),[])
        tests,parts = fixtures(HERE)
        self.assertEqual(len(records),12)
        for i,r in enumerate(records):
            stage,rank = divmod(i,4)
            self.assertEqual(r["inbound"],[records[4*j+(rank^(1<<j))]["packet"] for j in range(stage)])
            self.assertEqual(r["scope"],digest(parts[rank]["scope"]))
            self.assertEqual((r["stage"],r["rank"]),(stage,rank))
            self.assertEqual(r["native"],[16,10,1])
            group = members(rank,stage)
            other = records[4*stage+(group & -group).bit_length()-1]
            self.assertEqual(other["statistics"],r["statistics"])
            for x,y in zip(other["estimators"],r["estimators"],strict=True):
                self.assertEqual((x["solution"],x["actions"]),(y["solution"],y["actions"]))
        plans,report = combined(records)
        self.assertEqual(plans,doc("plans"))
        self.assertEqual(report,doc("cluster"))
        sdk = doc("sdk")
        self.assertEqual(sdk["plans"],digest(plans))
        self.assertEqual(sdk["report"],digest(report))
        self.assertEqual(set(sdk["observations"]),set(plans))
        for name,executed in sdk["observations"].items():
            stage,row = name.split("_",1)
            self.assertEqual(executed,report["results"][stage][row]["counts"][:3])
        fixed = doc("rounded")
        for view,epoch in ORDER:
            label = ("p31" if view=="terms" else "unit31")+"_8_"+epoch
            self.assertEqual(pack(plans["2_"+view+"_"+epoch]),fixed[label])


if __name__=="__main__":
    unittest.main()
