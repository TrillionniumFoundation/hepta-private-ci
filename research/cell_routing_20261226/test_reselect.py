import unittest
from collections import Counter
from reselect_gate import FLEX, FRAME, rank, packet


class ReselectTests(unittest.TestCase):
    def test_frame(self):
        self.assertEqual(FRAME.size,260)
        all_rows, lost = Counter({():65535}), Counter({():65530})
        self.assertEqual(rank(packet(all_rows,lost)),bytes(range(45,65)))
        all_rows[108,] = 65532
        lost[108,] = 65530
        self.assertEqual(rank(packet(all_rows,lost)),bytes([108,*range(45,64)]))

    def test_invalid(self):
        for n,m,a,b in [(1,1,0,0),(3,2,2,0),(3,2,0,1),(3,1,3,2)]:
            with self.assertRaises(ValueError):
                rank(packet(Counter({():n,(46,):a}),Counter({():m,(46,):b})))

    def test_variance(self):
        all_rows = Counter({():64})
        for k in FLEX:
            all_rows[k,] = k-45
        self.assertEqual(list(rank(packet(all_rows,Counter())))[:5],[77,76,78,75,79])
