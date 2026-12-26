from fractions import Fraction as F
from unittest import TestCase

import numpy as np

from ..direct_cache.wire import Prior
from ..direct_history.wire import stats
from ..direct_process.test_process import sample
from ..direct_schur.exact import P
from .plane import RANDOM,guarded,propose,representable
from .replay import panel,replay
from .wire import EXTRA,admit


class Plane(TestCase):
    def test_prices(self):
        prev = Prior(1,bytes(144))
        yes = [True]*7
        self.assertEqual(EXTRA,245)
        for mode in ("previous","matched","random"):
            self.assertTrue(admit(mode,prev,2,yes,2000,1755))
            self.assertFalse(admit(mode,prev,2,yes,2000,1756))
            self.assertFalse(admit(mode,None,2,yes,2000,1755))
            self.assertFalse(admit(mode,prev,3,yes,2000,1755))
            self.assertFalse(admit(mode,prev,2,yes[:6]+[False],2000,1755))

    def test_pivots(self):
        state = stats(np.ones((2,P)),np.ones(2))
        terms = [F(0)]*(2*P+5)
        old = np.zeros(P),1.
        _,_,reason,_ = guarded(state,RANDOM,RANDOM,old,terms,terms)
        self.assertEqual(reason,"dependent")
        invalid = terms.copy()
        invalid[-1] = F(100)
        self.assertEqual(propose(state,(F(1),F(0),F(1)),invalid)[1],"pivot")
        alt = RANDOM.copy()
        alt[:128] *= -1
        _,_,reason,bounds = guarded(state,RANDOM,alt,old,terms,[F(100)]*len(terms))
        self.assertEqual(reason,"uncertain")
        self.assertTrue(bounds[0]<0<bounds[1])

    def test_rounding(self):
        self.assertFalse(representable(RANDOM,RANDOM,1.,2.**-55))
        self.assertTrue(representable(RANDOM,RANDOM,1.,2.**-52))

    def test_cost_and_order(self):
        blocks = sample()
        normal,_ = panel(blocks)
        earlier = normal["previous"]
        altered = list(blocks)
        altered[1] = [(x,1-y,t) for x,y,t in blocks[1]]
        later,_ = replay(altered,"previous")
        for i in (0,1):
            self.assertEqual(earlier["waves"][i]["predictor"],later["waves"][i]["predictor"])
        self.assertEqual(normal["plain"]["later"],normal["matched"]["later"])
        self.assertEqual({v["reason"] for v in earlier["waves"]},{"single","accepted","uncertain"})
        for i,v in enumerate(earlier["waves"]):
            self.assertLessEqual(v["train"],0.)
            self.assertEqual(v["fee"]-normal["plain"]["waves"][i]["fee"],int(v["active"])*EXTRA)
