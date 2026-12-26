from fractions import Fraction as F
import json
import unittest

import numpy as np

from prefix import HERE
from retail_pointer import context, tokens
from teachers_eval import forecast
from teachers_fit import LABELS


class TestTeachers(unittest.TestCase):
    def test_disabled(self):
        c = context(dict(order_id="0", items=[
            dict(product_id="1", item_id="A", price=3, options={}, name="Desk Lamp"),
            dict(product_id="2", item_id="B", price=4, options={}, name="Desk Fan")]),
            (tokens("desk fan"),))
        heads = np.zeros((30,65),dtype=np.int64)
        pool = heads[0]
        plans, costs, on = forecast(c, heads,pool,[0,0])
        self.assertEqual(on, 0)
        self.assertEqual(costs["combined"], 0)
        self.assertEqual(plans["combined"], [0,1])
        self.assertEqual(plans["always"], [1,0])
        plans, costs, on = forecast(c, heads,pool,[65535,0])
        self.assertEqual(on, 1)
        self.assertEqual(costs["combined"], 15)
        self.assertEqual(plans["random"], [1,0])
        self.assertEqual(plans["free"], [0,1])

    def test_sources(self):
        fit = json.loads((HERE/"teachers_lock.json").read_bytes())["fit"]
        for name, z in fit.items():
            self.assertEqual(set(z["counts"]), set(LABELS)-{name})
            self.assertEqual(sum(t["size"] for t in z["folds"]), 5*sum(z["counts"].values()))
            self.assertEqual(sum(f["missing"] for f in z["folds"]), 0)

    def test_panel(self):
        out = json.loads((HERE/"teachers_results.json").read_bytes())
        self.assertEqual(set(out["panels"]), set(LABELS))
        for p in out["panels"].values():
            baseline = p["results"]["rule"]
            self.assertEqual((len(p["sizes"]), sum(p["sizes"])), (36,284))
            for v in p["results"].values():
                d = list(map(F,v["delta"]))
                self.assertEqual(sum(d), F(v["hit"])-F(baseline["hit"]))
                self.assertEqual(v["passed"], sum(d)>0 and min(d)>=0
                                 and F(v["full"]) >= F(baseline["full"]) and v["work"] <= p["cap"])
        self.assertEqual(out["passes"]["combined"],1)


if __name__ == "__main__":
    unittest.main()
