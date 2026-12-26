import unittest
from collections import Counter
import numpy as np
from .cluster import cluster,dictionary,design,closest,opening


class Topic(unittest.TestCase):
    def test_input(self):
        def data(reply):
            return dict(turns=[dict(speaker="USER",utterance="Go Now go!"),
                               dict(speaker="SYSTEM",utterance=reply),
                               dict(speaker="USER",utterance=reply)])
        self.assertEqual(opening(data("a")),opening(data("b")))
        self.assertEqual(opening(data("x"))[("go",)],2)
        self.assertIn(("go","now"),opening(data("z")))
        self.assertNotIn(("x",),opening(data("x")))

    def test_vocabulary(self):
        rows = [Counter({(str(i),):2,("any",):1}) for i in range(9) for k in range(8)]
        rows.append(Counter({("rare",):8}))
        v = dictionary(rows)
        self.assertEqual(len(v),10)
        x = design(rows,v)
        self.assertEqual(x[-1].nnz,0)
        a = cluster(x[:-1])
        b = cluster(x[:-1])
        np.testing.assert_array_equal(a,b)
        self.assertEqual(len(np.unique(closest(x[:-1],a)[:,0])),8)
        self.assertEqual(closest(x[-1],a)[0].tolist(),list(range(8)))
        np.testing.assert_allclose(np.linalg.norm(a,axis=1),1)
