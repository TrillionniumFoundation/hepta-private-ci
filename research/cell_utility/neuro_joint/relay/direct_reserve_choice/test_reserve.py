import unittest
from fractions import Fraction as F
from itertools import product
from .anchor import policies,mixtures
from .execute import Budget,schedule,confirm,calendar,ZERO
from ..direct_queue.test_queue import mock


class Risk(unittest.TestCase):
    def test_receipts(self):
        state = Budget(12,True,0)
        q,i = state.choose(1)
        r,j = state.choose(2)
        self.assertEqual((i,j),(1,0))
        with self.assertRaises(ValueError):
            state.apply(q,confirm(r,1))
        state.apply(r,confirm(r,1))
        self.assertEqual(state.used,12)
        state.apply(q,confirm(q,1))
        self.assertEqual(state.used,2)
        with self.assertRaises(ValueError):
            state.apply(q,confirm(q,1))
        self.assertEqual(state.choose(2)[1],0)

    def test_late(self):
        rows = mock([(0,1),(1,2),(2,3),(3,4)],(1,1,1,1))
        for delay,paid in ((0,3),(1,2),(None,1)):
            stats,_,_,_ = schedule(rows,calendar(rows,ZERO),[F(0),F(1),F(0)],False,delay,0,16,True)
            self.assertEqual(stats["accepted"],paid)
            self.assertLessEqual(stats["peak10"],16)

    def test_exhaustive(self):
        for limit in (0,12,16,24):
            for lead in (0,1):
                for offers in product((0,1),repeat=4):
                    for bits in product((0,1),repeat=4):
                        for flags in product((0,1),repeat=4):
                            account = Budget(limit,True,0)
                            path = []
                            for i,z,flag in zip(offers,bits,flags,strict=True):
                                req,a = account.choose(i)
                                path.append(a)
                                if flag:
                                    account.apply(req,confirm(req,z))
                            changes = sum(u!=v for u,v in zip((lead,*path),path))
                            # This imputes maximum possible unobserved fallback rewards.
                            loss = 10*sum(a and not b for a,b in zip(path,bits))+changes-int(lead!=0)
                            self.assertLessEqual(loss,account.used)
                            self.assertLessEqual(account.high,limit)

    def test_training_rule(self):
        fit = {"airline":{"rate":[F(0),F(1),F(1,3)],"rows":4},
               "retail":{"rate":[F(1),F(0),F(1,3)],"rows":4}}
        self.assertEqual(policies(fit)[0]["worst"],2)
        self.assertTrue(all(order[0]!=2 for p,order in mixtures(fit)["at"]))


if __name__=="__main__":
    unittest.main()
