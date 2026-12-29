import json
from pathlib import Path
import shutil
import tempfile
import unittest
import numpy as np
import model as M
from lexicon import WEIGHT, encode, ID, calibrate
from verify import audit


class TestWrittenLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m,cls.w=M.load_model('compact')

    def test_storage_and_recompile(self):
        w,r=M.compile_field(self.m)
        self.assertLess(float(np.max(abs(w-self.w))),2e-5)
        self.assertEqual(r['editor']['projected_edit_rank'],32)

    def test_longest(self):
        self.assertEqual(encode('add a test for a new feature'.split()),[ID['qa_phrase'],ID['proposal_phrase']])
        self.assertEqual(encode(['zzzz']),[31])
        self.assertEqual(len(encode(['error']*50)),12)

    def test_domain(self):
        for v in ([],[[True]],[[0]*13],[[-1]],[[32]],[[1.1]],[['1']],[[]]):
            with self.assertRaises(ValueError):
                M.inputs(v)

    def test_unit_effect_and_rollback(self):
        before=M.digest(self.m.head)
        seqs=[[j] for j in range(32)]
        original=self.w.copy()
        z=M.predict(self.m,self.w,seqs)
        np.testing.assert_allclose(z,calibrate(WEIGHT),atol=4e-5,rtol=0)
        blank=M.predict(self.m,M.blank(self.m.d),seqs)
        self.assertEqual(blank.argmax(1).tolist(),[0]*32)
        self.assertGreater(int(np.sum(blank.argmax(1)!=z.argmax(1))),8)
        self.assertTrue(np.array_equal(z,M.predict(self.m,original,seqs)))
        self.assertEqual(before,M.digest(self.m.head))

    def test_padding(self):
        s=[[1,4],[6],[3,17,23,2,4,5,1],[31]]
        x,lens=M.inputs(s)
        k,_=self.m.run(x)
        expected=M.readout(k,self.w,lens)
        for i,l in enumerate(lens):
            k[i,l:]=0
        self.assertTrue(np.array_equal(expected,M.readout(k,self.w,lens)))
        for i,v in enumerate(s):
            np.testing.assert_allclose(expected[i], M.predict(self.m,self.w,[v])[0],atol=1e-4)

    def test_tampering_and_cross_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            for p in ('route.npz','build.json'):
                shutil.copy(M.ROOT/'results'/'compact'/p,path/p)
            with self.assertRaises(ValueError):
                M.load_model('0.1B',path)
            with (path/'route.npz').open('ab') as f:
                f.write(b'x')
            with self.assertRaises(ValueError):
                M.load_model('compact',path)

    def test_metrics(self):
        self.assertEqual(audit()['audited_decisions'],2160)

if __name__=='__main__':
    unittest.main()
