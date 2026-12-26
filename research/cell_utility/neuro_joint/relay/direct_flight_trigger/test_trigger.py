import unittest
from .kernel import CODES, FLAGS, FRAME, fixtures, pack
from ..direct_flight_retry.policy import decide


class Trigger(unittest.TestCase):
    def test_all_fields(self):
        rows = list(fixtures())
        self.assertEqual(sum(t[2] == 0 for t in rows), 192)
        self.assertEqual(len(rows), 204)
        for data, size, status, expected in rows:
            if not status:
                code, *raw = FRAME.unpack(data)
                values = tuple(tuple(raw[i::4]) for i in range(4))
                self.assertEqual(data, pack(CODES[code], *values))
                self.assertEqual(size, 64)
                self.assertEqual(FLAGS.unpack(expected), decide(CODES[code], *values))

    def test_mixed(self):
        triples = tuple(range(8))
        slots = tuple(k % 3 for k in triples)
        arms = tuple(1-((k >> p) & 1) for k, p in zip(triples, slots))
        value = decide("conditional", triples, slots, arms, (0,)*8)
        self.assertEqual(value, (False,)+(True,)*7)
