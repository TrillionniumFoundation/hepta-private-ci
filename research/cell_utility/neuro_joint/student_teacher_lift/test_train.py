from unittest import TestCase
from . import train as t


class Moments(TestCase):
    def test_prior(self):
        w=tuple((j-42)*101 for j in range(t.WIDTH))
        self.assertEqual(t.head(t.zero(),w),w)
        self.assertEqual(t.head(t.zero()),(0,)*85)

    def test_withdraw(self):
        row=t.g.host.Visible(True,False,False,1,0,1)
        state=t.a.State("cancel",(True,False),(row,))
        ep=t.b.Record(2,1,(state,),(0,))
        alt=t.b.Record(0,2,(state,),(1,))
        pair=t.moments([ep,alt])
        self.assertTrue(t.same(t.step(pair,t.moments([ep]),-1),t.moments([alt])))
        self.assertEqual(t.details([ep,alt])["sources"],[1,0,1])
