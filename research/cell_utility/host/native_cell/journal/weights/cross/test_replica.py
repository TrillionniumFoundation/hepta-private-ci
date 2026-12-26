import unittest
from pathlib import Path
import json


def stable(x,p=""):
    if not isinstance(x,dict):
        return x
    result={}
    for key,value in x.items():
        path=p+"/"+key
        if key.endswith("_ns") or path in ("/binary_bytes","/costs/partitioned/from_cell",
                                           "/costs/pooled/from_cell"):
            if type(value) is not int or value<0:
                raise ValueError(path)
        else:
            result[key]=stable(value,path)
    return result


class Replay(unittest.TestCase):
    def test_costs(self):
        root=Path(__file__).resolve().parent
        a,b=[json.loads((root/name).read_bytes()) for name in ("results.json","replica.json")]
        self.assertEqual(stable(a),stable(b))
        for row in (a,b):
            for name in ("protected","shared_bp","shared_ls"):
                self.assertEqual(sum(r[name]["errors"] for r in row["aggregate"].values()),80)
            for key,amount in (("cold",858980),("protected",96380)):
                costs=row["costs"][key]
                self.assertEqual(sum(costs[z+"_"+d] for z in ("load","query") for d in ("sent","received")),amount)
                self.assertEqual(costs["query_n"],960)
