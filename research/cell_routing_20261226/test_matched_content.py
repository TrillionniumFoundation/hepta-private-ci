"""Score accounting only. The PyTorch path separately reconstructs each panel."""
import unittest

import matched_content_check as audit


class ContentAudit(unittest.TestCase):
    def setUp(self):
        self.data = audit.read("matched_content.json")
        self.row = self.data["rows"][2]

    def fail_check(self):
        with self.assertRaises(ValueError):
            audit.check(self.data)

    def test_complete(self):
        self.assertEqual(audit.check(self.data),audit.read("matched_content_summary.json"))

    def test_decomposition(self):
        self.row["parts"]["shared"]["scores"]["edit"]["symbols"][1] += .0001
        self.fail_check()

    def test_nonfinite(self):
        self.row["content"]["column"]["excluded"]["pair_offset"][0] = float("nan")
        self.fail_check()

    def test_seed(self):
        self.row["seed"] += 1
        self.fail_check()

    def test_scale(self):
        self.row["content"]["column"]["excluded"]["mean"][1] += .0001
        self.fail_check()

    def test_one_input(self):
        self.row["content"]["column"]["shared"]["composed_offset"][0] += .0001
        self.fail_check()

    def test_removal(self):
        self.row["removal"]["changed_coordinates"] = 256*28*29+1
        self.fail_check()

    def test_wrong_source(self):
        self.data["source"] = self.data["reference"]
        self.fail_check()

    def test_activation(self):
        self.data["active"] = 0
        self.fail_check()

    def test_settlement(self):
        self.data["settlement"] = True
        self.fail_check()


if __name__=="__main__":
    unittest.main()
