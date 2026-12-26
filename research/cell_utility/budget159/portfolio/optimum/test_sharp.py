from fractions import Fraction as F
from unittest import TestCase
from .cover import certificate
from .sharp import repair


class RationalRecovery(TestCase):
    def test_tied_charge(self):
        half = F(1,2)
        # Selected column has one positive, the outside competitor a separate half unit.
        rows = [[F(1),F(0)],[F(0),half]]
        for eps in (F(1,2**55),F(-1,2**55)):
            proposal = [half+eps,F()]
            self.assertEqual(certificate(rows,[0],proposal),max(F(),eps))
            t = repair(rows,[0],proposal)
            self.assertEqual(t,[half,F()])
            self.assertEqual(certificate(rows,[0],t),0)

    def test_invalid_reconstruction(self):
        rows = [[F(1),F(2)]]
        self.assertGreater(certificate(rows,[0],repair(rows,[0],[F()])),0)
