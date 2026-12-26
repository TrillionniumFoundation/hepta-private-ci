from pathlib import Path
import unittest
from ...reproduce import read

HERE = Path(__file__).parent


class Published(unittest.TestCase):
    def test_exact(self):
        r = read(HERE,"results.json")
        f = read(HERE.parent,"forest.json")
        for k in ("words","trees"):
            self.assertEqual(r["captured"][k],f[k])
        x = r["inverse"]
        self.assertEqual(x["eligible"],f["knots"])
        n = r["captured"]["counts"]["compared"]
        self.assertEqual(n,f["rows"]["continuations"])
        self.assertEqual(n,sum(x["single_round"].get(k,0) for k in ("early","equal","late")))
        d = r["distance"]
        self.assertEqual(d["records"],2*x["eligible"]+3)
        self.assertEqual(d["native_evaluations"],12*d["records"])
        self.assertEqual(d["compared_workspace_bytes"],3168*d["records"])
        self.assertEqual(r["adoptions"],0)
