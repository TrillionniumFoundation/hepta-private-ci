import unittest
import numpy as np

if __package__:
    from .cell import Cell, solve, moments
else:
    from cell import Cell, solve, moments


class Online(unittest.TestCase):
    def setUp(self):
        self.x = np.eye(65, dtype=np.uint8)[:5]
        self.x[:, -1] = 1
        self.y = np.array([0,1,2,1,0])
        self.model = Cell(self.x.astype(float), self.y, 3, np.zeros((65,0)), False)

    def play(self, key, allow=True):
        self.model.begin(key, allow)
        return [self.model.predict(x) for x in self.x]

    def test_no_update_without_both(self):
        m = self.model
        original = m.beta.copy()
        for key, allow, success in (((20,1),False,True),((8,3),True,False)):
            self.play(key,allow)
            if not allow:
                self.assertEqual(len(m.pending),0)
            with self.assertRaises(ValueError):
                m.settle(key,success,self.y)
            self.assertIsNone(m.settle(key,success))
            self.assertFalse(m.pending)
            self.assertIsNone(m.last)
            np.testing.assert_array_equal(m.beta,original)
            self.assertFalse(m.contributions)

    def test_replay_and_bounds(self):
        m = self.model
        key = (7,1)
        self.play(key)
        with self.assertRaises(ValueError):
            m.begin((7,2),True)
        for bad in (None, self.y.astype(float), self.y+3, self.y[:-1]):
            with self.assertRaises(ValueError):
                m.settle(key,True,bad)
        err, ticks = m.settle(key,True,self.y)
        self.assertLess(err,1e-10)
        self.assertEqual(ticks,0)
        with self.assertRaises(ValueError):
            m.settle(key,True,self.y)
        with self.assertRaises(ValueError):
            m.begin(key,True)

    def test_withdraw_and_revoke(self):
        m = self.model
        original = m.beta.copy()
        for key in ((5,0),(7,0),(5,2)):
            self.play(key)
            m.settle(key,True,self.y[::-1])
        m.withdraw(5)
        x, y = np.vstack([self.x]*2).astype(float), np.r_[self.y,self.y[::-1]]
        np.testing.assert_array_equal(m.beta, solve(*moments(x,y,3)))
        with self.assertRaises(ValueError):
            m.begin((5,3),True)
        m.withdraw(7)
        np.testing.assert_array_equal(m.beta,original)

    def test_frozen_until_terminal(self):
        a = self.model
        a.begin((2,0),True)
        results = [a.predict(self.x[0]) for _ in range(12)]
        self.assertEqual(len(set(results)),1)
        a.settle((2,0),True,np.full(12,2))
        a.begin((2,1),False)
        self.assertEqual(a.predict(self.x[0]),(0,2))


if __name__ == "__main__":
    unittest.main()
