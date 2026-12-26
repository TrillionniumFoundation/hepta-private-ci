import unittest
from .admission import CAPS, POLICIES, FIELDS
from .study import restore, eligibility
from .report import read
from .run import lock, digest


class PublishedAdmission(unittest.TestCase):
    def test_cases(self):
        result = read("results")
        grants = read("../direct_flight_grant/results")
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["grants"],digest(grants))
        for name in ("original","exchanged"):
            data = result[name]["observed"]
            self.assertEqual(data["fields"], list(FIELDS))
            for panel,old in zip(data["panels"], grants[name]["observed"]["panels"], strict=True):
                m = panel["m"]
                self.assertEqual(m,old["paid"])
                for method,case in panel["info"].items():
                    fee = case["fee"]
                    self.assertEqual(case["outside"],eligibility(m,panel["wire"],fee))
                    if any(case["outside"]):
                        continue
                    for mode,items in case["methods"].items():
                        for b in CAPS:
                            protected, informed, variants = restore(panel,method,mode,b)
                            self.assertLessEqual(protected, informed)
                            self.assertEqual(protected, variants[-1][0][8])
                            for k,(row,stress) in zip(POLICIES,variants,strict=True):
                                self.assertEqual(len(row),len(FIELDS))
                                self.assertEqual(row[0],int(b >= 512))
                                self.assertEqual(sum(row[1:5]),row[0])
                                self.assertEqual(row[5]+row[6],m)
                                self.assertEqual(row[7]+row[8],row[6])
                                self.assertTrue(row[8] == row[9] <= protected)
                                self.assertEqual(row[10],1000*row[8])
                                self.assertEqual(row[11],8000*row[9])
                                self.assertEqual(row[16],10000*row[9]-sum(row[10:16]))
                                self.assertEqual(row[19],int(not sum(row[10:16])))
                                self.assertEqual(stress[0],case["paths"])
                                self.assertTrue(0 <= stress[4] <= row[16]+b <= stress[5])
