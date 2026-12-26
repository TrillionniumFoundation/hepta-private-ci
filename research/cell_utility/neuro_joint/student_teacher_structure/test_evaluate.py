from unittest import TestCase

from . import evaluate as e


class Results(TestCase):
    def test_loss(self):
        rate = [64]*48
        equal = [e.k.SCALE//4]*48
        model = [e.k.SCALE//2]*48
        exact = e.prediction(equal,rate,equal)
        self.assertEqual(exact["squared"],"0")
        self.assertEqual(exact["brier"],"3/16")
        wrong = e.prediction(model,rate,equal)
        self.assertEqual(wrong["squared"],"1/16")
        self.assertEqual(wrong["brier"],"1/4")
        self.assertEqual(wrong["posterior_brier"],"1/4")
        self.assertEqual(wrong["posterior_regret"],"1/16")
        self.assertNotIn("posterior_regret",e.prediction(model,rate,None))

    def test_stops(self):
        data,values = e.effects([510]*48,[e.Q(-1,100)]*48)
        self.assertEqual(data["within"],"-1/50")
        self.assertEqual(data["errors"],48)
        self.assertEqual(values[0],e.Q(-1,50))
