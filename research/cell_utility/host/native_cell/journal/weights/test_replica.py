from pathlib import Path
import json
import unittest

HERE=Path(__file__).resolve().parent
VARIES={"program_bytes","lifecycle/restart/sent","lifecycle/restart/received",
        "totals/restart/sent","totals/restart/received",
        "totals/pooled/from_cell","totals/partitioned/from_cell"}


def semantic(x,prefix=""):
    if not isinstance(x,dict):
        return x
    out={}
    for k,v in x.items():
        path=prefix+"/"+k if prefix else k
        if k=="ns" or k.endswith("_ns") or path in VARIES:
            if type(v) is not int or v<=0:
                raise ValueError(path)
        else:
            out[k]=semantic(v,path)
    return out


class Replay(unittest.TestCase):
    def test_replica(self):
        first=json.loads((HERE/"results.json").read_bytes())
        other=json.loads((HERE/"replica.json").read_bytes())
        self.assertEqual(semantic(first),semantic(other))
        for row in (first,other):
            costs={k:sum(r[k]["reads"] for r in row["arms"].values())
                   for k in row["arms"]["S"]}
            teaching=row["totals"]["teaching"]["calls"]
            saving=costs["frozen"]-costs["protected"]
            self.assertEqual(teaching//saving+1,2)
            self.assertEqual(costs["partitioned"],costs["protected"])
            self.assertEqual(costs["table"],costs["protected"])
            self.assertEqual(costs["unprotected"],costs["protected"])
