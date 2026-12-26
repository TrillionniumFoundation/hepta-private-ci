import unittest
import numpy as np

from head_profile import B
from table_gate import build, encode, packet, relative
from table_source import cpp_table, generate


class Table(unittest.TestCase):
    def test_all_nibbles(self):
        w = np.array([[B,-B,B,-B]*16+[B], [-B,-B,-B,-B]*16+[-B]], dtype=np.int64)
        x = np.unpackbits(np.arange(16, dtype=np.uint8)[:, None], axis=1,
                          bitorder="little")[:, :4]
        x = np.tile(x, (1,16)).reshape(4,4,64)
        np.testing.assert_array_equal(encode(x), np.tile(np.arange(16)[:,None], (1,16)))
        t = build(w)
        self.assertEqual(relative(t,w,x), 32)
        self.assertEqual(len(packet(t,x)), 4+2048+256)
        self.assertEqual(t[1,0,15], 0)
        self.assertEqual(t[0,0,5], 6*B)
        w[:, -1] = 0
        self.assertTrue(np.array_equal(t, build(w)))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            build(np.ones((1,65), dtype=np.int64)*(B+1))
        with self.assertRaises(ValueError):
            encode(np.full((1,2,64), 2, dtype=np.uint8))

    def test_variant(self):
        self.assertIn(b"table_committee_v1",generate(True))
        self.assertNotIn(b"block_sum",generate(False))
        self.assertIn("table_reference(",cpp_table())


if __name__ == "__main__":
    unittest.main()
