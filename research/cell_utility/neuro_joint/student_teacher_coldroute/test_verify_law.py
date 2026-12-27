from .cold_law import stopped
from .verify_law import crossing
from unittest import TestCase


class Verify(TestCase):
    def test_numeric(self):
        for history in [
            [(24,24,24),(39,39,39),(39,39,40)],
            [(11,4,0),(0,0,1),(0,0,1),(24,0,0),(1,20,22)],
            [(0,0,0),(26,12,0),(16,100,18),(13,70,9),(9,13,5)],
            [(30,30,30),(70,70,70),(6,14,10),(11,10,11)],
            [(0,48,45),(48,0,45),(0,48,45),(48,0,45)],
        ]:
            self.assertEqual(crossing(history),stopped(history))
