from unittest import TestCase

import numpy as np
from hint_trial import gain,run,score


class Trial(TestCase):
    def test_gain_gate(self):
        y=np.arange(-1,6)
        a=y.copy()
        old=(a+1)%6
        keep=np.ones(7,bool)
        g=gain(y,y>=0,a,old,6)
        self.assertEqual((g["wins"],g["tail"]),(6,"1/64"))
        pred=dict(adaptive=a,bp=old,prior=old,pooled=a,fixed=old)
        self.assertTrue(score(y,keep,y>=0,pred,6)["passed"])
        self.assertFalse(score(y,keep,keep,pred,6)["passed"])
        r=score(y,keep,y>0,pred,6)
        self.assertFalse(r["passed"])
        self.assertEqual(r["missed"],1)
        self.assertEqual(r["arms"]["adaptive"]["closed"],6)

    def test_test_labels_do_not_change_actions(self):
        r=np.random.default_rng(530)
        q=dict(x=r.normal(size=(28,16)),y=np.arange(28)%7,p=r.normal(size=(7,16)),
               group=np.arange(28),test=np.arange(100)%8-1,z=r.normal(size=(100,16)),
               keep=np.ones(100,bool))
        before=run(q)
        q["test"]=q["test"][::-1]
        q["keep"][::3]=False
        after=run(q)
        for k in ["served","actions","parameters","detector"]:
            self.assertEqual(before[k],after[k])
        self.assertNotEqual(before["panels"],after["panels"])
