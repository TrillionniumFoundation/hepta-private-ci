import json
import unittest
from . import verify_order as v

class OrderReplay(unittest.TestCase):
    def test_replay(self):
        self.assertEqual(v.verify(),dict(tables=47,coefficients=1232,best_minus_oracle=54,online_excess=11))
    def test_corruption(self):
        for key in ("selector","receipt","gate","counterfactual"):
            d=json.loads((v.HERE/"order_results.json").read_bytes())
            if key=="selector":
                d["rows"][17]["pick"]^=1
            elif key=="receipt":
                d["rows"][2]["physical"]["table_sha256"]="0"*64
            elif key=="gate":
                d["gates"]["beat_reset"]=True
            else:
                d["rows"][3]["replay"][7][0]+=1
            with self.assertRaises(ValueError):
                v.verify(d)
