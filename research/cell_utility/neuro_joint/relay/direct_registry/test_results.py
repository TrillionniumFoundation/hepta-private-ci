from hashlib import sha256
from math import comb
from unittest import TestCase

from .report import HERE,read


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = read("results.json")
        cls.domains = cls.output["domains"]

    def test_locked_inputs(self):
        self.assertEqual(self.output["source"],read("source.json"))
        for name,v in self.output["source"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),v)
        self.assertEqual(set(self.domains),{"airline","retail"})
        for d in self.domains.values():
            manifest = d["manifest"]
            k = manifest["k"]
            self.assertEqual(manifest["primary"],(k+1)//2)
            self.assertEqual(len(d["choices"]),k)
            best = 0
            for b in range(1,k+1):
                policies = d["choices"][str(b)]
                for v in policies.values():
                    self.assertEqual(v["mask"].bit_count(),b)
                    self.assertLess(v["mask"],1<<k)
                    self.assertLessEqual(v["rows"],policies["chosen"]["rows"])
                self.assertGreaterEqual(policies["chosen"]["rows"],best)
                best = policies["chosen"]["rows"]
            self.assertEqual(best,1)

    def test_actual_primary_and_controls(self):
        flags = []
        for record in self.domains.values():
            primary = str(record["manifest"]["primary"])
            k = record["manifest"]["k"]
            self.assertEqual(set(record["panels"]),{"gpt","claude","o4"})
            for p in record["panels"].values():
                actual = p["checked"]
                values = p["policies"][primary]["policies"]["chosen"]
                self.assertAlmostEqual(values["charged"],actual["loss"]["charged"])
                self.assertAlmostEqual(values["represented"],actual["loss"]["coverage"])
                self.assertAlmostEqual(values["episodes"],p["streams"]["chosen"]["observed"]/actual["counts"]["episodes"])
                flags.append(p["policies"][primary]["strict"])
                last = [0,0]
                for b in range(1,k+1):
                    line = p["policies"][str(b)]
                    self.assertEqual(line["count"],comb(k,b))
                    policies = line["policies"]
                    for x in policies.values():
                        self.assertLessEqual(x["represented"],x["rows"])
                        self.assertLessEqual(x["correct"],x["represented"])
                        self.assertAlmostEqual(x["correct"]+x["charged"],1)
                    for i,key in enumerate(("rows","correct")):
                        dist = line["distribution"][key]
                        self.assertGreater(dist["equal"],0)
                        self.assertGreaterEqual(dist["max"],last[i])
                        last[i] = dist["max"]
                        self.assertAlmostEqual(policies["chosen"][key]+dist["gap"],dist["max"])
                        self.assertLessEqual(max(v[key] for v in policies.values()),dist["max"])
        self.assertEqual(all(flags),self.output["success"])

    def test_timing(self):
        a,b = [read(k) for k in ("timing.json","timing_repeat.json")]
        for d,obj in self.domains.items():
            for t in obj["panels"]:
                x,y = [v[d]["panels"][t] for v in (a,b)]
                self.assertEqual(x["order"],y["order"][::-1])
                for row in (x,y):
                    for stage in ("masses","transform","all_budgets","audit"):
                        self.assertGreater(min(row[stage]),0)
