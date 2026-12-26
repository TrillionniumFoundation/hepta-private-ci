from unittest import TestCase
from .report import read
from .run import digest,lock


class Result(TestCase):
    def test_native(self):
        prior = read("../direct_flight_prior/results")
        current = read()
        self.assertEqual(current["source"],lock())
        self.assertEqual(current["previous"],digest(prior))
        self.assertEqual(current["checks"],dict(lengths=7,invalid=17,valid=40))
        dense = read("../direct_flight_update/results")
        self.assertEqual(current["dense"],digest(dense))
        for name in ("original","exchanged"):
            self.assertEqual(current[name],dense[name])
            self.assertEqual(len(current[name]),17)
            for a,b in zip(current[name],prior[name],strict=True):
                model = b["learning"]["mean"]
                old = b["profiles"]["mean"]
                self.assertEqual(sum(a["counts"]),8*12*384)
                self.assertEqual(a["counts"][1:],[model["cold"][0],model["repeat"][0]])
                self.assertEqual(a["forecasts"],model["forecast"])
                for k,v in (("candidates","candidates"),("published","messages"),("assignments","chosen"),
                            ("net","net"),("sales","sales"),("background","background")):
                    self.assertEqual(a[k],old[v])

    def test_timing(self):
        for seq,f in enumerate(("time","time_repeat")):
            row = read(f)
            self.assertEqual(row["reverse"],seq)
            for k in ("original","exchanged"):
                self.assertEqual(len(row[k]["native"]),8)
                self.assertEqual(row[k]["python"][2],17*96)
                self.assertEqual(len(row["density"]),10)
                for density in row["density"].values():
                    self.assertEqual(density["python"][2],32)
                    for key in row[k]["native"]:
                        self.assertEqual(density[key]["single"][2],32)
                for profile in row[k]["native"].values():
                    for stage,(_,_,entries) in profile.items():
                        self.assertEqual(entries,17*dict(project=1,service=1,predict=12).get(stage,96))
