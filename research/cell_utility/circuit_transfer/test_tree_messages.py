import unittest

import numpy as np

from laplace import D, describe
from tree_messages import DOWN, UP, header, orient, send, size, unpack


class Box:
    def send_bytes(self, b):
        self.b = b


class TestTrees(unittest.TestCase):
    def test_all_graphs(self):
        order = (0, 1, 2, 3)
        count = 0
        for graph in range(64):
            components = [{i} for i in order]
            e = describe(graph, order)[0]
            for a, b in e:
                x, y = (next(t for t in components if i in t) for i in (a, b))
                if x != y:
                    x.update(y)
                    components.remove(y)
            cycle = len(e) > 4-len(components)
            for offset in order:
                if cycle:
                    with self.assertRaises(ValueError):
                        orient(order, graph, offset)
                else:
                    p = orient(order, graph, offset)
                    self.assertEqual(sum(i is None for i in p.values()), len(components))
                    self.assertEqual({tuple(sorted((k, v))) for k, v in p.items() if v is not None},
                                     set(e))
            count += int(not cycle)
        self.assertEqual(count, 38)

    def test_frames(self):
        rng, box = np.random.default_rng(82), Box()
        a = rng.normal(size=(D, D))
        m, v = a+a.T, rng.normal(size=(D, 15))
        for direction in (UP, DOWN):
            stamp = header(3, 20, 16, 0, 3, direction, 15)
            n = send(box, stamp, v, m if direction == UP else None)
            self.assertEqual(n, size(direction, 15))
            u, w = unpack(box.b, stamp, direction, 15)
            np.testing.assert_array_equal(u, v)
            if direction == UP:
                np.testing.assert_array_equal(w, m)
            else:
                self.assertIsNone(w)
            with self.assertRaises(ValueError):
                unpack(box.b, header(4, 20, 16, 0, 3, direction, 15), direction, 15)
            for change in (box.b[:-1], box.b+b"0", box.b[:-8]+np.float64(np.nan).tobytes()):
                with self.assertRaises(ValueError):
                    unpack(change, stamp, direction, 15)
