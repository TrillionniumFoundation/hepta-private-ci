import unittest
import json
from suffix_report import HERE, report, read, grid, FIT


class Trial(unittest.TestCase):
    def test_published(self):
        self.assertEqual(report(),json.loads((HERE/"suffix_report.json").read_bytes()))

    def test_arms(self):
        for method,index in FIT.items():
            rows = read(method)
            locks = json.loads((HERE/("shared_"+method+"_lock.json")).read_bytes())
            self.assertEqual(set(locks),set(rows))
            for k,p in rows.items():
                self.assertEqual(p["colon"]["sha256"],locks[k][method]["grid"][index]["sha256"])
                for value in p.values():
                    for group in value["probe"].values():
                        self.assertTrue(all(c=="1" or n=="0" for c,n in
                                            zip(group["changed"],group["new"],strict=True)))
                    if method=="joint":
                        self.assertLess(value["max_deficit"],1.e-6)

    def test_no_format(self):
        arms = read("joint")
        for v in arms.values():
            v["bar"] = v["colon"]
        self.assertTrue(all(abs(x)<1.e-9 for x in grid(arms,"")["interaction"].values()))

    def test_unpaired(self):
        arms = read("joint")
        next(iter(arms.values()))["bar"]["probe"]["colon"]["new"] = "1"
        with self.assertRaises(ValueError):
            grid(arms,"")
