import unittest
from .run import lock,root
from .report import read
from .policy import HOUR,OPTIONS


class Regression(unittest.TestCase):
    def test_chain(self):
        train,choice,result = (read(k+".json") for k in ("training","decisions","results"))
        self.assertEqual(train["source"],lock())
        self.assertEqual(choice["training"],root(train))
        self.assertEqual(result["prior"],root(choice))
        self.assertEqual(len(result["reports"]),54)
        for name,v in train["policies"].items():
            self.assertIn(v["k"],OPTIONS[name.split("/")[-1]])
            self.assertEqual(result["reports"][name]["k"],v["k"])

    def test_limits(self):
        result = read("results.json")
        for key,v in result["plans"].items():
            self.assertEqual(sum(v["stops"].values()),HOUR)
            self.assertLessEqual(v["ranges"][4][1],5)
            if key.startswith("guard/"):
                self.assertLessEqual(v["ranges"][2][1],220)
                self.assertLessEqual(v["ranges"][3][1],96)
        for name,v in result["reports"].items():
            self.assertGreaterEqual(v["oracle"]["min"],0)
            self.assertGreaterEqual(min(v["oracle"]["grid"]),0)
            for field in ("fixed","zero","full","oracle"):
                self.assertEqual(sum(v[field]["width"]),HOUR)
                self.assertEqual(sum(v[field]["grid"]),v[field]["sum_grid"])


if __name__=="__main__":
    unittest.main()
