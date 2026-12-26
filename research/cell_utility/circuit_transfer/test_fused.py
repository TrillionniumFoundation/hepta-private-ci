import unittest

import numpy as np
from scipy import sparse

from hia_source import DIM, Q
from native_head import integer, quantize, rows


class Features(unittest.TestCase):
    def test_empty_request(self):
        x = rows(sparse.csr_matrix((1, DIM-1)))
        self.assertEqual(x.nnz, 1)
        self.assertEqual(x[0, -1], Q)

    def test_nonfinite(self):
        for v in (np.nan, np.inf, -np.inf):
            with self.assertRaises(ValueError):
                quantize(np.array([v]))

    def test_truncate_after_sum(self):
        x = sparse.csr_matrix([[1, 1]], dtype=np.int64)
        y = np.array([[Q-1, 1-Q], [Q-1, 1-Q]], dtype=np.int64)
        self.assertEqual(integer(x, y).tolist(), [[1, -1]])
        self.assertEqual((integer(x[:, :1], y[:1]) + integer(x[:, 1:], y[1:])).tolist(),
                         [[0, 0]])


if __name__ == "__main__":
    unittest.main()
