from hashlib import sha256
from unittest import TestCase
from .report import HERE,read


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")
        cls.records = cls.data["domains"]

    def test_registry_and_versions(self):
        source = read("source.json")
        self.assertEqual(source,self.data["source"])
        for k,v in source.items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v,k)
        for d in self.records.values():
            manifest,training = d["manifest"],d["training"]
            self.assertLessEqual(manifest["subset"],manifest["full"])
            self.assertEqual(manifest["overlap"],0)
            self.assertEqual(training["revision"],training["learned"])
            self.assertEqual(training["learned"]+training.get("failed",0),32)
            self.assertTrue(d["withdrawn"])

    def test_censoring_and_losses(self):
        passed = []
        for d in self.records.values():
            self.assertEqual(set(d["panels"]),{"gpt","claude","o4"})
            for p in d["panels"].values():
                c = p["counts"]
                e,r = c["episodes"],c.get("rejected",0)
                self.assertEqual(e,4*d["manifest"]["held_tasks"])
                self.assertEqual(p["profiles"]["full"]["observed"],e)
                self.assertEqual(p["profiles"]["limited"].get("observed",0),e-r)
                self.assertEqual(p["profiles"]["limited"].get("denied",0),r)
                self.assertEqual(c["prefix_differences"]==0,p["equal"])
                full,limited,early = (p["loss"][k] for k in ("full","limited","provisional"))
                self.assertEqual(full["counts"]["targets"],limited["counts"]["targets"])
                self.assertEqual(full["always_reply"],limited["always_reply"])
                self.assertAlmostEqual(early["always_reply"],full["always_reply"])
                if p["equal"]:
                    self.assertLessEqual(full["charged"],early["charged"])
                    self.assertLessEqual(early["charged"],limited["charged"])
                    self.assertEqual(early["counts"]["represented"]-limited["counts"]["represented"],
                                     c.get("prior_earlier",0)+c.get("prior_at_refusal",0))
                    self.assertEqual(full["counts"]["represented"]-limited["counts"]["represented"],
                                     p["loss"]["excluded_full"]["counts"]["represented"])
                ok = p["equal"] and not r and max(limited["charged"],full["charged"])<=full["always_reply"]
                self.assertEqual(p["pass_panel"],ok)
                passed.append(ok)
        self.assertEqual(self.data["success"],all(passed))

    def test_timing(self):
        a,b = [read(name) for name in ("timing.json","timing_repeat.json")]
        for d,record in self.records.items():
            for teacher in record["panels"]:
                x,y = a[d]["panels"][teacher],b[d]["panels"][teacher]
                self.assertEqual(x["order"],y["order"][::-1])
                for run in (x,y):
                    for name in ("full","limited"):
                        self.assertGreater(min(run[name]["stream"]),0)
