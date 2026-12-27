import unittest
import numpy as np

from .actions import classify, known, WAIT


class TestPending(unittest.TestCase):
    def test_more_specific(self):
        query = np.array([[1, 2, 3, 4, 5, 6], [0]*6], dtype=np.uint8)
        positive = np.array([[1, 2, 3, 4, 5, 6, 0]], dtype=np.uint8)
        unknown = np.array([[1, 2, 3, 4, 5, 7]], dtype=np.uint8)
        known_only = known(positive)
        self.assertEqual(classify(known_only, query).tolist(), [WAIT, WAIT])
        self.assertEqual(classify(known_only, query, permission=True).tolist(), [WAIT, 0])
        self.assertEqual(classify(known_only, query, unknown, permission=True).tolist(), [1, 0])

    def test_veto(self):
        query = np.array([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 0]])
        negative = known(np.array([[1, 2, 3, 4, 5, 7, 1]]))
        self.assertEqual(classify(negative, query, permission=True).tolist(), [WAIT, 0])
        uncertain = np.array([[1, 2, 3, 4, 5, 7]])
        self.assertEqual(classify(negative, query, uncertain, permission=True).tolist(), [0, 0])

    def test_tied(self):
        query = np.array([[1, 2, 3, 4, 5, 6]])
        for status in (0, 1):
            table = known(np.column_stack((query, [status])))
            self.assertEqual(classify(table, query, query, permission=True).item(),
                             0 if status else WAIT)


if __name__ == "__main__":
    unittest.main()
