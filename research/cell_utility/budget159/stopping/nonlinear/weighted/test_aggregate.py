import unittest
import numpy as np

if __package__:
    from .aggregate import packet, receive, parse, dictionary, masses, within
else:
    from aggregate import packet, receive, parse, dictionary, masses, within


class Aggregation(unittest.TestCase):
    def setUp(self):
        self.u = np.zeros((65, 1))
        self.key = dictionary("01"*32, self.u)
        self.groups = np.array([2,2,3])
        self.a = np.zeros((3, 66))
        self.a[:,64] = 1
        self.rows = [packet(self.key, t, self.a, np.eye(3), self.groups, True) for t in range(3)]

    def test_weights(self):
        np.testing.assert_array_equal(within(self.groups, True)[0], [.25,.25,.5])
        self.assertEqual(masses({0:5,1:1}, "both"), {0:3,1:3})
        self.assertEqual(masses({0:5,1:1,2:2}, "source"), {0:2,1:2,2:4})
        self.assertEqual(masses({0:5,1:1,2:2}, "task"), {0:5,1:1,2:2})

    def test_replay(self):
        def update(rows, n):
            return receive(rows, self.key, self.u, 3, "both", range(n))[0]
        first = update(self.rows, 3)
        np.testing.assert_allclose(first[64], np.array([.25,.25,.5])*9/13)
        np.testing.assert_allclose(update(self.rows[:2], 2)[64], np.array([.25,.25,.5])*6/10)
        np.testing.assert_array_equal(first, update(self.rows[::-1], 3))
        for rows in (self.rows[:-1], self.rows+[self.rows[1]], [self.rows[1]]*3):
            with self.assertRaises(ValueError):
                update(rows, 3)

    def test_header(self):
        v = self.rows[0]
        for raw, key, task in [(v[:-1], self.key, True), (v, bytes(32), True), (v, self.key, False)]:
            with self.assertRaises(ValueError):
                parse(raw, key, 66, 3, task)


if __name__ == "__main__":
    unittest.main()
