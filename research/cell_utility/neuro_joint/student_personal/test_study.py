from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from . import train,moments as m,menu as u,study


class Integral(unittest.TestCase):
    def test_single_sign(self):
        for n in m.SIZES:
            pairs,total=study.first_sign_only("high",n)
            self.assertEqual(sum(mass for _,mass in pairs),total)
            self.assertEqual(sum(p*mass for p,mass in pairs)/total,(F(7,10)*n+1)/(n+2))

    def test_exact_binary_predictions(self):
        # Artificial menu with two perfect, opposing predictions and no query cost.
        values=np.zeros((len(u.CASES),3,2,4),dtype=np.int64)
        values[:,:,:,1]=1
        values[:,1,0,0]=1
        values[:,2,1,0]=1
        selector=u.Selector(values*u.SCALE)
        profiles=study.profile_scores(selector,values)
        def score(depth,method):
            return study.tasks(selector,profiles,None,"half",len(u.CASES),depth,method)["net"]
        self.assertEqual(score(0,"oracle"),F(1,2))
        self.assertEqual(score(1,"oracle"),F(41,50))
        self.assertEqual(score(1,"last"),score(3,"last"))
        self.assertGreater(score(3,"oracle"),score(3,"last"))

    def test_records(self):
        report=json.loads((train.HERE/"results.json").read_bytes())
        for filename,stamp in report["sources"].items():
            self.assertEqual(sha256((train.HERE/filename).read_bytes()).hexdigest(),stamp)
        self.assertEqual(report["audit"]["endpoint_checks"],192)
        self.assertEqual(report["audit"]["unauthorized"],0)
        self.assertEqual(report["passes"],all(report["results"][k]["passes"]
                                               for k in ("balanced","skewed")))
        for scenario,panel in report["results"].items():
            self.assertEqual(panel["passes"],all(panel["checks"].values()))
            self.assertEqual(set(panel["estimates"]),set(map(str,m.SIZES)))
            actual=panel["estimates"]["64"][3]
            self.assertEqual(actual["net"],float(F(panel["exact_net"])))
            self.assertAlmostEqual(panel["oracle_gap"],panel["controls"]["oracle"][3]["net"]-actual["net"])
            for group in (panel["estimates"],panel["controls"]):
                for series in group.values():
                    for d,item in enumerate(series):
                        self.assertAlmostEqual(item["net"],item["complete"]-item["wrong_proposal"]-
                                               (1-item["covered"]+item["questions"])/10)
                        self.assertLessEqual(item["net"],panel["controls"]["oracle"][d]["net"]+1e-12)
            if scenario in ("balanced","variable"):
                self.assertEqual(panel["controls"]["oracle"][0],panel["controls"]["ignore"][0])
