from fractions import Fraction
import unittest
import retained_moments_check as audit


class Summary(unittest.TestCase):
    def setUp(self):
        self.data = audit.read("retained_moments.json")
        self.first = self.data["rows"][0]

    def reject(self):
        with self.assertRaises(ValueError):
            audit.check(self.data)

    def test_record(self):
        x = audit.check(self.data)
        self.assertEqual(x,audit.read("retained_moments_summary.json"))
        self.assertEqual(x["failures"],0)

    def test_failure_visible(self):
        self.first["orders"]["reverse"].update(prediction=.01,beyond=17)
        self.assertEqual(audit.check(self.data)["failures"],17)

    def test_failure_cannot_be_hidden(self):
        self.first["orders"]["reverse"].update(prediction=.01)
        self.reject()

    def test_partial(self):
        self.data["rows"].pop()
        self.reject()

    def test_duplicate(self):
        self.data["rows"][2] = self.first
        self.reject()

    def test_negative(self):
        self.first["stale_max"] = -.5
        self.reject()

    def test_missing_order(self):
        self.first["orders"].pop("reverse")
        self.reject()

    def test_empty(self):
        self.data["empty_rejected"] = False
        self.reject()

    def test_layout(self):
        self.data["layout"][0]["new_gap"] = 1e-22
        self.reject()

    def test_nonfinite(self):
        self.first["orders"]["stream"]["weight"] = float("inf")
        self.reject()

    def test_counterexample(self):
        r = audit.counterexample()
        w0,w1 = (Fraction(r[k][-1]) for k in ("left","right"))
        self.assertEqual(w0,Fraction(700,171))
        self.assertGreater(w1-w0,1)


if __name__=="__main__":
    unittest.main()
