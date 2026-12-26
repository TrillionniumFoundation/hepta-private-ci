import unittest
from shared_report import get, result
from shared_cone import MENU


class Audit(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(result(),get("shared_report"))

    def test_native(self):
        for m in MENU:
            a = get("shared_report")[m]
            self.assertEqual(a["c"]["rows"],3914+8*(345+329+32))
            self.assertEqual(a["c"]["changed"],0)
            self.assertLess(a["c"]["maximum"],.001)

    def test_all(self):
        for method in MENU:
            cases = get("shared_"+method+"_lock")
            for v in cases.values():
                for i,row in enumerate(v[method]["grid"]):
                    self.assertEqual(row["params"],list(MENU[method][i]))
                    if method!="all_bp":
                        a = row["report"]
                        self.assertLess(abs(a["absolute_gap"]),1.e-6*max(1,a["primal"]))
                        if method=="cone":
                            self.assertLess(a["contrast_error"],1.e-9)
                        else:
                            self.assertLess(a["max_deficit"],1.e-5)
