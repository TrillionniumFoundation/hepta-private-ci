from hashlib import sha256
from unittest import TestCase
from .study import read,HERE


class CostRule(TestCase):
    def test_frozen(self):
        result = read(HERE,"results.json")
        self.assertEqual(result["source"],read(HERE,"exposed.json")["source"])
        for k,v in result["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(result["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertTrue(result["passed"])
        self.assertEqual(result["adoptions"]+result["payments"],0)
        self.assertEqual(result["overlap"],dict(unique=4096,common=0,previous=656,extra=22432))
        r,p = result["reasons"],result["paths"]
        self.assertEqual(sum(r.values()),4096)
        self.assertEqual((r["no_real_saving"],r["duration"],r["used"]),(75,7,30))
        self.assertEqual(p["total"],729*r["used"])
        self.assertEqual(p["cheaper"],p["paid_less"])
        self.assertEqual(p["earlier"]+p["paid_more"],0)
        for i in ("learned","independent"):
            for j in ("coupled","separate"):
                row = result["law"][i][j]
                self.assertTrue(row["passed"] and all(row["checks"].values()))
                self.assertGreater(row["paired"][0],0)
                self.assertEqual(row["values"]["swap"]["calls"],row["values"]["proposed"]["calls"])
                self.assertEqual(row["changes"],dict(changed=30,calls_up=0,calls_down=0,
                    mean_up=30,mean_down=0,no_strict_mean_gain=0,J_up=30,J_down=0))
