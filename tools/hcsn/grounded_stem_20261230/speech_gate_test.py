import json
import unittest
import numpy as np
import speech_gate_cell as c
import speech_gate_eval as e


class Gate(unittest.TestCase):
    def test_equal_cost(self):
        v=np.random.default_rng(8).random((2,3,50,len(c.vc.SOUNDS_IN_ORDER)))
        flex=c.vc.align(v)[0]
        r=np.array([min(4.,np.log(.44/t)**2/.35**2) for _,_,t in c.vc.WORDS])
        expected=8*np.rint(4096*flex)+np.rint(4096*r)[None,:]
        np.testing.assert_array_equal(c.align(v,c.vc.WORDS,.44),expected)
        self.assertEqual(len(c.RIVALS),25)
        for text,parts,_ in c.RIVALS:
            self.assertEqual(len(text),len(parts))
            self.assertEqual(sum(parts),100)
            self.assertTrue(set(text).issubset(c.NAMES))

    def test_silence(self):
        f=c.features(np.zeros(16000))
        for p in c.decisions(np.array([f])).values():
            self.assertEqual(int(p[0]),-1)

    def test_tie_and_revert(self):
        f=np.array([[i,1,1,400,300,k,1] for i,k in enumerate([39,40,100])])
        o=c.decisions(f)
        np.testing.assert_array_equal(o["content"],[-1,1,2])
        np.testing.assert_array_equal(o["strong"],[-1,-1,2])
        np.testing.assert_array_equal(o["base"],[0,1,2])

    def test_matched(self):
        m=e.match(np.array([1,3,0,-1]),np.array([1,3,3,3]),np.array([1,-1,3,-1]))
        self.assertEqual(m["expected_correct"],1.)
        self.assertEqual(m["expected_other"],.5)
        self.assertAlmostEqual(m["within_output_correct"],1+1/3)

    def test_matrix(self):
        v=np.zeros((10,11),int)
        v[:,:10]=np.eye(10,dtype=int)
        r=e.paired(v,np.array([0,1,2,-1]),np.array([0,2,-1,4]))
        self.assertEqual((r["correct"],r["wrong"],r["abstain"]),(1,0,2))
        self.assertEqual((r["conflict_issued"],r["other_issued"]),(1,1))

    def test_results(self):
        for name,n in (("dev",e.DEV),("test",e.N)):
            src=e.HERE/f"speech_gate_{name}_results.json"
            if not src.exists():
                continue
            r=json.loads(src.read_bytes())
            self.assertEqual(r["n_digits"]+r["n_other"],n)
            for k,a in r["arms"].items():
                self.assertEqual(a["correct"]+a["wrong"]+a["reject"],r["n_digits"])
                self.assertEqual(a["all_issued"],a["correct"]+a["wrong"]+a["other_issued"])
                self.assertEqual(a["correct"],np.array(a["per_digit_confusion"]).trace())
                if "random_baseline" in a:
                    self.assertEqual(a["all_issued"],a["random_baseline"]["kept"])
            for tag,k in (("usps",2007),("uci",3823)):
                for z in r["panels"][tag].values():
                    self.assertEqual(z["same"]+z["conflict"]+z["other_pairs"],k*n)
                    self.assertEqual(z["same"],z["correct"]+z["wrong"]+z["abstain"])


if __name__=="__main__":
    unittest.main()
