"""Check the frozen decision rule without access to the held-out coordinates."""
import unittest
import numpy as np

from kernel_fifth import CLOCK,ROOT,checked,decision,validate
from kernel_trial import compare
from massive_panel import order


class Fifth(unittest.TestCase):
    def test_block_independence(self):
        ids=sorted(map(str,range(360)),key=order)
        x=dict(selection=[[int(k),0] for k in ids],count=3600,
               exact="0"*3600,normalized="1"*54+"0"*3546)
        with self.assertRaisesRegex(ValueError,"overlap"):
            validate(x,{"39"})
        with self.assertRaisesRegex(ValueError,"frozen"):
            validate(x,set())
        x["exact"]="1"*55+"0"*3545
        with self.assertRaisesRegex(ValueError,"normalization"):
            validate(x,set())

    def test_source_not_locale(self):
        y=np.zeros(70,dtype=int)
        predictions={a:y.copy() for a in ("kernel","bp","ridge")}
        mask=np.ones(70,dtype=bool)
        same=compare(y,predictions,mask)
        self.assertFalse(same["quality"])
        predictions["bp"][:50]=1
        r=compare(y,predictions,mask)
        self.assertTrue(r["quality"])
        self.assertFalse(r["both_tails"])
        self.assertEqual(r["groups"]["seen"]["effect"]["bp"]["sign_tail"],"1/32")
        predictions["bp"][:60]=1
        r=compare(y,predictions,mask)
        self.assertTrue(r["both_tails"])
        self.assertEqual(r["groups"]["new"]["effect"]["bp"]["sign_tail"],"1/64")
        mask[:60]=False
        c=compare(y,predictions,mask)
        self.assertFalse(c["quality"])
        t=checked(ROOT/"kernel_clock.json",CLOCK)
        a=decision(dict(all=r,clean=c),t)
        self.assertTrue(a["speed_at_quality"] and not a["clean"])
        self.assertFalse(decision(dict(all=c,clean=r),t)["speed_at_quality"])
        t["medians_ns"]["kernel"][2]=t["medians_ns"]["bp"][2]
        with self.assertRaisesRegex(ValueError,"clock"):
            decision(dict(all=r,clean=c),t)

    def test_group_loss_vetoes_pooled_improvement(self):
        y=np.zeros(80,dtype=int)
        predictions={a:y.copy() for a in ("kernel","bp","ridge")}
        predictions["kernel"][0]=1
        predictions["bp"].reshape(-1,10)[:,4:]=1
        r=compare(y,predictions,np.ones(80,dtype=bool))
        self.assertFalse(r["quality"])
        self.assertEqual(r["groups"]["seen"]["effect"]["ridge"]["gain"],-1)
        self.assertEqual(r["groups"]["new"]["effect"]["bp"]["gain"],48)


if __name__=="__main__":
    unittest.main()
