import json
from hashlib import sha256
from pathlib import Path
import unittest

from .select_window import COSTS, SEARCH, FIXED, region


class Release(unittest.TestCase):
    def test_margins(self):
        root = Path(__file__).resolve().parent
        r = json.loads((root/"windows_eval.json").read_bytes())
        self.assertEqual(r["choices"],sha256((root/"windows.json").read_bytes()).hexdigest())
        for dom in ("airline","retail"):
            for c in COSTS:
                panel = r[dom][str(c)]
                for section in [panel["all"],*panel["sources"]]:
                    data = section["methods"]
                    def counts(name):
                        z = data[name]
                        self.assertTrue(0<=z["gain"]<=z["paid"]<=section["trials"])
                        self.assertEqual(z["net"],64*z["gain"]-c*z["paid"])
                        return (z["gain"],z["paid"])
                    for name in SEARCH:
                        z = data[name]
                        self.assertEqual(region(counts(name),map(counts,FIXED)),z["region"])
                        self.assertEqual(z["best_fixed_gap"],z["net"]-max(data[m]["net"] for m in FIXED))
                for name in SEARCH+FIXED:
                    for k in ("net","gain","paid"):
                        self.assertEqual(panel["all"]["methods"][name][k],
                            sum(group["methods"][name][k] for group in panel["sources"]))

    def test_main(self):
        r = json.loads(Path(__file__).with_name("windows_eval.json").read_bytes())
        for dom,margin in (("airline",-484),("retail",-514)):
            z = r[dom]["2"]["all"]["methods"]
            self.assertEqual(z["window"]["best_fixed_gap"],margin)
            self.assertLess(z["robust"]["best_fixed_gap"],0)
