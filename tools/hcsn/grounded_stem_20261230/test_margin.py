import json
import unittest
import numpy as np
import margin_eval as e
import margin_cell as m


class Margin(unittest.TestCase):
    def test_exact_tie(self):
        a = np.array([[0]*10,[4,5]+[20]*8,[8,9]+[16]*8])
        self.assertEqual(m.gap(a).tolist(),[0,200,111])
        for g in [0,149,150,151,999,1000]:
            self.assertEqual(m.filter_one(3,True,g,150),3 if g >= 150 else -1)
            self.assertEqual(m.filter_one(3,False,g,150),-1)

    def test_old_and_new(self):
        q = m.mc.ink8(m.mc.old.additions()[0][::60])
        old,_shape,_vm = m.mc.run(q)
        v,_ = m.image_batch(q)
        np.testing.assert_array_equal(v[:,0],old[m.mc.MAIN])
        a = np.array([[2,1,0,0,980],[4,1,1,150,150],[-1,0,0,0,0]])
        cols = m.columns(v,a)
        np.testing.assert_array_equal(cols["main"][1], [-1,4,-1])
        m.verify_columns(v,a,cols)

    def test_fake_counts(self):
        x = {"same":{"correct":10,"wrong":2,"released":12},"conflict":{"false_release":108}}
        self.assertEqual(e.thin(x,3)["expected_conflict"],27)
        self.assertIsNone(e.thin(x,13))

    def test_audit(self):
        for k in ("dev","transfer"):
            path=e.HERE/f"margin_{k}_results.json"
            if not path.is_file():
                continue
            data=json.loads(path.read_bytes())
            n=2007 if k=="dev" else 3823
            prev=(10**9,10**9)
            for name in ("base","vote",*m.CUTS):
                r=data["routes"][name]
                a,b=r["same"],r["conflict"]
                self.assertEqual(a["n"],60*n)
                self.assertEqual(b["n"],540*n)
                self.assertEqual(a["released"]+a["abstain"],60*n)
                self.assertEqual(a["correct"]+a["wrong"],a["released"])
                self.assertLessEqual(a["released"],prev[0])
                self.assertLessEqual(b["false_release"],prev[1])
                prev=a["released"],b["false_release"]
                v=np.array(r["visual"]["true_by_pred_then_reject"])[:,:10]
                t=np.array(r["audio"]["true_by_pred_then_reject"])[:,:10]
                self.assertEqual(int((v*t).sum()),a["released"])
                self.assertEqual(int(v.diagonal() @ t.diagonal()),a["correct"])
                self.assertEqual(int((v @ t.T).sum()-a["released"]),b["false_release"])
                self.assertEqual(r["released_after_precommit_cancel"],0)
                self.assertEqual(sum(r["missing_false_release"].values()),0)
                self.assertAlmostEqual(r["equal_positive_coverage"]["image_only"]["expected_conflict"],
                                       a["released"]*9)


if __name__=="__main__":
    unittest.main()
