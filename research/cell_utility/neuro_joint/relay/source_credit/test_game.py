from unittest import TestCase

import numpy as np

from .game import COLLAPSE,FULL,duplicates,online,shapley
from .panels import dialogue_values,service_group
from .scoring import bootstrap


class Attribution(TestCase):
    def test_negative(self):
        mask = np.arange(512)
        raw = 3.*(mask&1)+3.*((mask>>8)&1)-((mask>>1)&1)
        expected = np.zeros(9)
        expected[0],expected[1] = 3.,-1.
        np.testing.assert_allclose(shapley(raw,FULL),expected,atol=1e-12)
        # OR game. Even row-level deduplication lets two voters combined
        # receive more than a single actor if there are substitutes.
        game = ((COLLAPSE&3)>0).astype(float)
        prior,_,dedup,merged = duplicates(game,3)
        np.testing.assert_array_equal(prior,merged)
        self.assertAlmostEqual(prior[0],.5)
        self.assertAlmostEqual(dedup[0]+dedup[8],2./3.)

    def test_order(self):
        games = np.tile(np.array([int(m).bit_count() for m in range(512)],float),(8,1))
        for i in range(8):
            invalid = (np.arange(512)&(1<<i))!=0
            games[i,invalid] = np.nan
        report = online(games,np.ones(8,int))
        self.assertEqual(report["orders"]["count"],40320)
        self.assertAlmostEqual(report["aggregate"]["utility"],4.)
        np.testing.assert_allclose(report["aggregate"]["shapley"],np.arange(7,-1,-1)/7.)
        self.assertEqual(report["orders"]["last_nonzero"],0)
        with self.assertRaises(ValueError):
            shapley(games[1],3)

    def test_equal_dialogues(self):
        x = np.ones((3,1))
        q,y = np.full(3,.5),np.array([0.,1.,1.])
        f = np.zeros((1,512))
        f[0,1::2] = .5
        base,values = dialogue_values(x,q,y,np.array([0,1,1]),f)
        np.testing.assert_array_equal(base,[.25,.25])
        np.testing.assert_array_equal(values[:,1],[-.75,.25])
        self.assertEqual(bootstrap(values)["draws"],4000)
        for services,kind in ((["A"],"known"),(["B"],"unseen"),(["A","B"],"mixed")):
            self.assertEqual(service_group(dict(services=services),{"A"}),kind)
