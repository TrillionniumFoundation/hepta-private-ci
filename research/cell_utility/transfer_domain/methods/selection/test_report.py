import json
import unittest
from prefix import root
from .fit import HERE


class Report(unittest.TestCase):
    def test_failure(self):
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["training"],root(json.loads((HERE/"frozen.json").read_bytes())))
        self.assertEqual(r["passed"],all(r["criteria"].values()))
        self.assertEqual({k for k,v in r["criteria"].items() if not v},{"new_method"})
        self.assertEqual(r["stats"]["mean_CM"]["groups"]["new_method"]["ranked"],35)
        self.assertEqual(r["stats"]["original_C"]["groups"]["new_method"]["ranked"],64)
        for method,a in r["stats"].items():
            parts = r["strata"][method]
            for field,n in parts["all"].items():
                self.assertEqual(parts["first"][field]+parts["later"][field],n)
                self.assertEqual(parts["repeat"][field]+parts["switch"][field],parts["later"][field])
            self.assertEqual(parts["all"]["ranked"]+parts["all"]["wrong_provider"],
                             parts["all"]["method_only"])
            self.assertEqual(parts["all"]["final"],a["groups"]["calls"]["final"])
            self.assertEqual(a["errors"]["missed"],2083)
            self.assertEqual(a["errors"]["false_positive"],1069)
