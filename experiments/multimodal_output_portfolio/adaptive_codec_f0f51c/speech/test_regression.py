import unittest

import numpy as np
from media import crossfit, subset
from regression import baseline, net, recourse_data, transformed
from test_speech import sample


class RecourseTests(unittest.TestCase):
    def test_honest_targets(self):
        data = sample()
        data["actor"] = np.repeat(np.arange(6), 4)
        x, q = crossfit(data, 3)
        panel = recourse_data(data, 3)
        np.testing.assert_allclose(transformed(q, 0), net(q), atol=1e-15)
        for adaptive in (False, True):
            rule = baseline(x, q, panel, 4, 0.25, adaptive)
            routes = rule.routes(x)
            one = []
            for i in range(len(x)):
                a, carry = rule.begin(x[i : i + 1, 0])
                one.append(
                    a + 2 * int(a > 0 and rule.resume(carry, a, x[i : i + 1, a]))
                )
            np.testing.assert_array_equal(one, routes)
            shuffled = x.copy()
            shuffled[:, 3] = np.nan
            np.testing.assert_array_equal(rule.routes(shuffled), routes)
        changed = subset(data, slice(None))
        changed["wav"] = changed["wav"].copy()
        changed["wav"][:8, 16:20] = 0
        alt = recourse_data(changed, 3)
        for i in range(3):
            np.testing.assert_array_equal(alt[i][0], panel[i][0])
        self.assertFalse(np.array_equal(panel[3][0], alt[3][0]))


if __name__ == "__main__":
    unittest.main()
