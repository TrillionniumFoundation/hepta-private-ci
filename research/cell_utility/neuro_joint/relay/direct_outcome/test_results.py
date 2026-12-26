from hashlib import sha256
from unittest import TestCase

from prefix import root
from .report import HERE,read


class Results(TestCase):
    def test_training(self):
        train = read("training.json")
        self.assertEqual(train["source"],read("source.json"))
        self.assertEqual(root(train),read("results.json")["training"])
        for name,digest in train["source"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(len(train["models"]),6)
        for panel in train["models"].values():
            for name,arm in panel.items():
                n = 64 if name.endswith("16") else 32
                self.assertEqual((arm["n"],arm["mask_bytes"],arm["label_bytes"]),(n,n*3,n))
            self.assertEqual(panel["complement"]["success"]+panel["mix"]["success"],
                             panel["mix16"]["success"])

    def test_advantages(self):
        result = read("results.json")
        verdict = []
        for p in result["panels"].values():
            control = p["forecast"]
            for k,s in p["contrasts"].items():
                expected = control[k]["fitted"] if k!="constant" else control["mix"]["constant"]
                self.assertAlmostEqual(s["delta"],control["mix"]["fitted"]["brier"]-expected["brier"])
                verdict.append(s["interval"][1]<0)
        self.assertEqual(len(verdict),18)
        self.assertEqual(result["success"],all(verdict))

    def test_reassignment(self):
        count = saved = lost = extra = total = 0
        for p in read("results.json")["panels"].values():
            n = p["counts"]["trials"]
            total += n
            for name in ("mix","local"):
                for scenario,v in p["switch"][name].items():
                    self.assertEqual(sum(v["frequency"])*4,n)
                    self.assertEqual(sum(i*m for i,m in enumerate(v["frequency"])),v["count"])
                    self.assertAlmostEqual(v["gate"]-v["within"],v["delta_within"])
                    self.assertAlmostEqual(v["gate"]-v["uniform"],v["delta_uniform"])
                    self.assertAlmostEqual(v["gate"]-v["base"],(v["saved"]-v["lost"])/n)
                    self.assertAlmostEqual(v["net_10"],v["gain"]-.1*v["count"]/n)
                    self.assertEqual(v["count"],p["forecast"][name]["fitted"]["below"])
                    self.assertLessEqual(v["changed_on_switch"],v["unequal_masks"])
            case = p["switch"]["mix"]["same"]
            count += case["count"]
            saved += case["saved"]
            lost += case["lost"]
            extra += case["net_assistant_turns"]
        self.assertEqual((total,count,saved,lost,extra),(660,226,29,29,658))
