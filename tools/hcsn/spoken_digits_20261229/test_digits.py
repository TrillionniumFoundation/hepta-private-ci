import json, tempfile, unittest
from pathlib import Path
import numpy as np
from .front import DOC,basis,project,smoothing
from .native import Reader,slots,install
from .judge import score,SIZES,CONTROLS


class Check(unittest.TestCase):
    def test_transform(self):
        c=basis(32,8)
        np.testing.assert_allclose(c@c.T,np.eye(8),atol=1e-14)
        x=np.ones((600,32,16))
        y=project(smoothing(x))
        self.assertEqual(y.shape,(600,256))
        self.assertRaises(ValueError,project,np.zeros((600,32,32)))

    def test_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            reader=Reader(tmp)
            z=np.random.default_rng(10).integers(0,2**21+1,(600,256),dtype='<i8')
            p,a=install(z,Path(tmp),'example',reader)
            self.assertEqual(len(p),360)
            self.assertEqual(a['native_primary'],14400)
            self.assertEqual(a['diagnostic'],19200)
            self.assertEqual(a['different_targets'],240)

    def test_gate(self):
        entries,support,q=slots()
        truth=[entries[i][4] for i in q]
        idx=(DOC/'INDEX.json').read_bytes()
        p={k:truth if k in SIZES else [9]*360 for k in SIZES+CONTROLS}
        obj=dict(order=q.tolist(),predictions=p)
        calls=lambda:score(idx,json.dumps(obj).encode())['decisions']
        self.assertTrue(calls()['1B']['controls_passed'])
        self.assertFalse(calls()['1B']['expansion_passed'])
        p['dtw']=truth
        self.assertFalse(calls()['0.1B']['controls_passed'])
        obj['order'][0]=int(support[0])
        self.assertRaises(ValueError,calls)


if __name__=='__main__':
    unittest.main()
