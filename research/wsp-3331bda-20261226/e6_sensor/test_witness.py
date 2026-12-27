import json
from fractions import Fraction as F
import unittest

import sensor_witness as w
from test_strict import bucket


class PostAudit(unittest.TestCase):
    def test_known_ratio(self):
        raw, edit, protect = [bucket({v: F(1)}) for v in (F(0), F(1, 8), F(-1))]
        result = w.ratio((raw, edit), {'protected': protect}, 124999999999)
        self.assertEqual(result['active_probability'], '1/2')
        self.assertEqual(result['m'], [124999999999, 125000000001])

    def test_witness(self):
        d = json.loads((w.s.HERE / 'witness.json').read_bytes())
        self.assertEqual(d['source'], w.e.sha(w.s.RESULTS.read_bytes()))
        self.assertLess(F(d['both_before_at_most']), F(1, 20))
        self.assertGreaterEqual(F(d['both_through_at_least']), F(1, 20))
        doc = json.loads(w.s.RESULTS.read_bytes())['certificate']['all']
        self.assertEqual(doc['m'][0], d['m'][0])
        self.assertLessEqual(d['m'][1], doc['m'][1])
        self.assertGreaterEqual(d['m'][1], d['m'][0])
        self.assertLessEqual(d['m'][1] - d['m'][0], 1)
        self.assertEqual(doc['lower_by'], d['active'])


if __name__ == '__main__':
    unittest.main()
