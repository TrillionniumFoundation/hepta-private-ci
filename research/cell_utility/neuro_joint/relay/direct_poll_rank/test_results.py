import json
import unittest
from .report import read
from .run import HERE,root,lock,DOMAINS


class Test(unittest.TestCase):
    def test_links(self):
        result = read()
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["prior"],root(json.loads(
            (HERE/"../direct_poll_game/results.json").read_bytes())))

    def test_totals(self):
        table = read()["panels"]
        for d in DOMAINS:
            self.assertEqual(len(table[d]),10)
            for row in table[d].values():
                self.assertIn(row["active"]+row["inactive"],(68,152))
                self.assertLessEqual(row["recorded"]["optimal"]["sum_polls"],row["ready"]["optimal"]["sum_polls"])
                self.assertLessEqual(row["ready"]["optimal"]["sum_bytes"],row["unrestricted_byte_ceiling"])
                for field in ("sum_polls","sum_bytes"):
                    for policy in ("upper","mass"):
                        self.assertLessEqual(row["observed"][policy][field],row["recorded"][policy][field])
                    for mode in ("ready","recorded"):
                        optimum = row[mode]["optimal"][field]
                        self.assertLessEqual(optimum,min(row[mode][p][field] for p in ("upper","mass")))
                for mode in ("observed","recorded","ready"):
                    self.assertLessEqual(row[mode]["upper"]["peak_polls"],1)


if __name__=="__main__":
    unittest.main()
