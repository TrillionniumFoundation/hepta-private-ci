"""Exercise rational certificates, optimization and held-panel separation."""
import copy
import json
import unittest
from fractions import Fraction as F

import conditional_mix as cm
import conditional_certificate as cv


class MixtureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof=json.loads((cm.HERE/"conditional_mix.json").read_bytes())

    def test_corner(self):
        x,u,v,_=cm.simplex([[1,1],[0,1]],[3,1],[1,2])
        self.assertEqual((x,u,v),([2,1],[1,1],4))
        x,u,v,_=cm.simplex([[1],[2]],[1,0],[1])
        self.assertEqual((x,v,u),([0],0,[0,F(1,2)]))
        with self.assertRaises(ValueError):
            cm.simplex([[-1]],[0],[1])

    def test_regenerate(self):
        self.assertEqual(cm.run(),self.proof)

    def test_certificate(self):
        report=cv.check_all(self.proof)
        self.assertEqual(report,json.loads((cm.HERE/"conditional_certificate.json").read_bytes()))
        self.assertEqual((report["programs"],report["inequalities"]),(45,3195))
        self.assertEqual([r["held"]["edge_losses"] for r in report["costs"].values()],[10,15,10])
        self.assertEqual(report["costs"]["1"]["all"]["totals"][-1],"179219/1070")
        self.assertEqual(report["costs"]["4"]["held"]["totals"][-1],"-101/4")
        self.assertTrue(all(q["value"]=="0" for q in self.proof["solutions"]["4"]["all"].values()))

    def test_wrong_dual(self):
        p=copy.deepcopy(self.proof)
        p["solutions"]["1"]["all"]["5"]["dual"]=[]
        with self.assertRaises(ValueError):
            cv.check_all(p)

    def test_foreign_coordinate(self):
        p=copy.deepcopy(self.proof)
        p["solutions"]["1"]["0"]["3"]["dual"].append([24,"1"])
        with self.assertRaises(ValueError):
            cv.check_all(p)

    def test_weights(self):
        for bad in ([[0,"1"],[0,"1"]],[[1,"3/4"]],[[1,"-1"],[2,"2"]],[[71,"1"]]):
            p=copy.deepcopy(self.proof)
            p["solutions"]["1"]["all"]["3"]["prob"]=bad
            with self.assertRaises(ValueError):
                cv.check_all(p)


if __name__=="__main__":
    unittest.main()
