from fractions import Fraction
from hashlib import sha256
import json
from math import comb, factorial
from pathlib import Path
from unittest import TestCase


HERE = Path(__file__).parent
RESULT = json.loads((HERE/"results.json").read_bytes())


class Attribution(TestCase):
    def test_provenance(self):
        for key,expected in RESULT["source"].items():
            self.assertEqual(sha256((HERE/key).read_bytes()).hexdigest(),expected,key)
        self.assertEqual(RESULT["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(RESULT["overlap"],dict(common=0,last_1952=0,previous=656,unique=4096))
        self.assertEqual(RESULT["trace"],"fadeffaac6a9fc04c4d38f62316a2159128820012304297dedd2160a722abcef")
        self.assertEqual(RESULT["adoptions"]+RESULT["payments"],0)
        self.assertEqual(RESULT["actor_probes"],64)

    def test_primary(self):
        self.assertTrue(RESULT["primary"])
        for law,v in RESULT["law"].items():
            points = json.loads((HERE/(law+".json")).read_bytes())
            self.assertEqual(len(points),256)
            self.assertEqual(v["changes"][-1],50)
            self.assertTrue(all(v["checks"].values()) and v["passed"])
            self.assertLess(0,v["primary_J_interval"][0])
            for k in ("J","mean"):
                self.assertGreater(points[-1][k][0],points[0][k][1])
            for k in ("calls","pooled_CVaR95"):
                self.assertLess(points[-1][k][1],points[0][k][0])
            self.assertEqual(v["primary_shifts"]["J_down"],10 if law=="independent" else 0)
            for p in points:
                low,high = p["J"]
                self.assertLessEqual(low,high)
                for j in range(2):
                    value = p["mean"][j]-p["calls"][1-j]/100-p["pooled_CVaR95"][1-j]/4
                    self.assertAlmostEqual(low,value,places=14)

    def test_full_panel(self):
        proxy = json.loads((HERE/"checkpoints.json").read_bytes())["proxy"]
        for law,v in RESULT["law"].items():
            tab = json.loads((HERE/(law+".json")).read_bytes())
            a = v["attribution"]
            phi = [Fraction() for i in range(8)]
            improving = agree = total = 0
            for count in range(9):
                group = [i for i in range(256) if i.bit_count()==count]
                level = a["levels"][count]
                self.assertEqual(len(group),comb(8,count))
                self.assertEqual(level["subsets"],len(group))
                self.assertAlmostEqual(sum(tab[i]["J"][0] for i in group)/len(group),level["mean"],places=14)
                gains = losses = 0
                for key in group:
                    for i in range(8):
                        j = key|(1<<i)
                        if j==key:
                            continue
                        positive = tab[j]["J"][0]>tab[key]["J"][1]
                        negative = tab[j]["J"][1]<tab[key]["J"][0]
                        self.assertNotEqual(positive,negative)
                        gains += positive
                        losses += negative
                        agree += (proxy[j]>proxy[key])==positive
                        total += 1
                        phi[i] += (Fraction(tab[j]["J"][0])-Fraction(tab[key]["J"][0]))*Fraction(
                            factorial(count)*factorial(7-count),factorial(8))
                if count<8:
                    self.assertEqual((gains,losses),(level["marginals"]["gain"],level["marginals"]["loss"]))
                improving += gains
            self.assertEqual(total,1024)
            self.assertEqual(a["marginals"]["gain"],improving)
            self.assertEqual(improving,541 if law=="independent" else 605)
            self.assertEqual(a["proxy_agreement"],dict(agree=agree,disagree=total-agree))
            for i,p in enumerate(a["players"]):
                self.assertAlmostEqual(float(phi[i]),p["shapley"],places=15)
                self.assertAlmostEqual(tab[255]["J"][0]-tab[255-(1<<i)]["J"][0],p["delete_loss"],places=15)
            self.assertEqual(sum(phi),Fraction(tab[255]["J"][0])-Fraction(tab[0]["J"][0]))
