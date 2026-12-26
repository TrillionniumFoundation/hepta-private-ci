import unittest

import numpy as np
from delivery import decode, encode
from media import Outputs

from source import SCRIPTS


class Transfer(unittest.TestCase):
    def test_dictionary(self):
        y = Outputs(
            np.array([1]),
            np.zeros((1, 4, 800), dtype=np.int16),
            np.zeros((1, 4, 32, 32, 3), dtype=np.uint8),
            np.zeros((1, 32, 32, 3), dtype=np.uint8),
            None,
            None,
        )
        chosen = tuple(SCRIPTS.values())
        data = encode(y, scripts=chosen)
        self.assertEqual(data[0], b"We'll stop in a couple of minutes")
        self.assertEqual(decode(data, scripts=chosen)[0].tolist(), [1])
        for table in (("x", "y"), (b"I", b"I"), (b"I", b"")):
            with self.assertRaises(ValueError):
                encode(y, scripts=table)
        with self.assertRaises(ValueError):
            decode(data)
        with self.assertRaises(ValueError):
            decode(encode(y), scripts=chosen)


if __name__ == "__main__":
    unittest.main()
