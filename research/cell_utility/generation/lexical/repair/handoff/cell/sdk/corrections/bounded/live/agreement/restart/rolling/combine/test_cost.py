import unittest

from .......codec import width
from ........telemetry.coder import fixed
from .....pipe import menu
from .....stream import encode
from ........telemetry.model import Predict
from .recover_cost import proposal, results, end, exposure, read


class Charges(unittest.TestCase):
    def test_wire(self):
        masses = Predict("history", None)
        for n in (1, 2, 3, 7, 9, 17, 128):
            values = [x % 7 for x in range(n)]
            self.assertEqual(6+len(menu(values, False))+len(fixed(values)), proposal(n))
            packet, _ = encode(False, values, [masses.forecast(v) for v in values])
            self.assertLessEqual(7+len(packet), results(n))
            self.assertEqual(7+(1+width(7**n)+7)//8, results(n))
        self.assertEqual((proposal(65535), results(8*65535), end()), (90117, 183988, 58))

    def test_exposure(self):
        charges = exposure(read("summary.json"))
        self.assertEqual(charges, read("recover_cost.json"))
        for value in charges["service"].values():
            self.assertEqual(value["transmitted"], 53908)
            self.assertLess(value["single_retry_bound"], value["transmitted"])
