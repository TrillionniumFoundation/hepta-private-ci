import io
import json
import unittest
import numpy as np
import pyarrow as pa
from scipy.io import wavfile
import group_risk_gsc as g


class Speech(unittest.TestCase):
    def test_decode(self):
        f=io.BytesIO()
        wavfile.write(f,16000,np.zeros(16000,dtype="i2"))
        b=pa.RecordBatch.from_pydict({"audio":[{"bytes":f.getvalue(),"path":"ignore"}]})
        raw=b.column("audio").field("bytes").to_pylist()[0]
        self.assertEqual(g.decode(raw).shape,(8000,))
        self.assertEqual(g.read_one(raw)[0][0],-1)

    def test_rectangular(self):
        rng=np.random.default_rng(1234)
        yi=rng.integers(0,10,size=80)
        vi=rng.integers(-1,10,size=80)
        actual=rng.integers(-1,10,size=60)
        pred=rng.integers(-1,10,size=60)
        v=np.zeros((10,11),int)
        np.add.at(v,(yi,vi),1)
        obs=g.counts(v,actual,pred)
        ref=np.zeros_like(obs)
        for j,(y,d) in enumerate(zip(actual,pred,strict=True)):
            for t,p in zip(yi,vi,strict=True):
                accepted=int(p>=0 and d==p)
                if y==-1:
                    ref[j,5]+=accepted
                elif y!=t:
                    ref[j,3]+=1
                    ref[j,4]+=accepted
                else:
                    ref[j,0]+=1
                    ref[j,1 if p==y else 2]+=accepted
        np.testing.assert_array_equal(obs,ref)

    def test_weights(self):
        v=np.zeros((10,11),int)
        v[:,:10]=np.eye(10,dtype=int)
        actual=np.array([0,1,1,1,-1])
        p=np.array([0,2,2,2,0])
        who=np.array([1,2,2,2,3])
        r=g.compute(v,p,actual,who)
        self.assertEqual(r["matched_correct"],1)
        self.assertEqual(r["false_release"],3)
        self.assertEqual(r["unknown_false"],1)
        self.assertEqual(r["speaker_blocks"]["speaker_normalized_release_risk"],.5)

    def test_summary(self):
        path=g.HERE/"group_risk_gsc_results.json"
        if not path.exists():
            return
        d=json.loads(path.read_bytes())
        self.assertEqual(d["n_digits"]+d["n_other"],g.N)
        for name,n in (("usps",2007),("uci",3823)):
            old=(10**13,10**13,10**13)
            for k in ("base","vote",*g.gr.CUTS):
                r=d["panels"][name][k]
                self.assertEqual(r["same"]+r["conflicts"]+r["unknown_tasks"],n*g.N)
                self.assertEqual(r["matched_correct"]+r["matched_wrong"]+r["matched_abstain"],r["same"])
                self.assertEqual(r["all_bad"]+r["matched_correct"],r["all_released"])
                current=(r["matched_correct"],r["false_release"],r["unknown_false"])
                self.assertTrue(all(a<=b for a,b in zip(current,old,strict=True)))
                old=current
                self.assertEqual(r["speaker_blocks"]["n_groups"],d["digit_groups"])


if __name__=="__main__":
    unittest.main()
