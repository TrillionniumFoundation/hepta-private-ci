import unittest

import numpy as np

from massive_data import ROOT,checked
from menu_inputs import first,public,receive,sixth
from menu_trial import compare,development,group,outcome,surgery


class Trial(unittest.TestCase):
    def test_sixth_source_panel_is_disjoint(self):
        x,y,clean=sixth()
        self.assertEqual((x.shape,y.shape,int(clean.sum())),((2900,64),(2900,),2852))
        self.assertTrue((y.reshape(-1,10)==y.reshape(-1,10)[:,0,None]).all())

    def test_opposite_tails_and_ties(self):
        y=np.zeros(120,int)
        mask=np.ones((12,10),bool)
        direct=y.copy()
        base=y.copy()
        base[:50]=1
        report=group(dict(prior=y,ridge=y,bp=base,direct=direct),y,mask)
        a=dict(seen=report,new=report)
        self.assertEqual(report["effects"]["bp"]["tail"],"1/32")
        self.assertEqual(outcome(a,dict(test=report)),dict(quality=True,sign_support=False))
        base[50:60]=1
        better=group(dict(prior=y,ridge=y,bp=base,direct=direct),y,mask)
        yes=outcome(dict(seen=better,new=better),dict(test=better))
        self.assertEqual(yes,dict(quality=True,sign_support=True))
        self.assertEqual(compare(mask,mask)["tail"],"1")
        direct[59]=1
        lacks=group(dict(prior=y,ridge=y,bp=base,direct=direct),y,mask)
        self.assertFalse(outcome(a,dict(test=lacks))["quality"])

    def test_training_manifest_and_observation(self):
        d,x=public()
        s=checked(ROOT/"clinc_s.json","8051c1f3b2b5c43c24399c96b818ac632320a3ba7797931b36214eb2ed102c4a")
        v,t=receive("s",s,d["owners"])
        self.assertEqual((x.shape,v.shape),((10450,63),(1800,)))
        self.assertGreater(t,0)
        s["rows"][19][0][0][2]=-1
        with self.assertRaisesRegex(ValueError,"menu"):
            receive("s",s,d["owners"])

    def test_prior_workload_reproduced_and_removable(self):
        a=first()
        d,m=development(a)
        self.assertEqual([d["dev"][k]["hits"] for k in ("prior","ridge","bp")],[234,251,247])
        self.assertEqual(surgery(a,d["search"]["params"],a.dev)["states"],128)


if __name__=="__main__":
    unittest.main()
