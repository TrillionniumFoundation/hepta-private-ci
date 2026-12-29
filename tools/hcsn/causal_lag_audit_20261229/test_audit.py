"""Small offline regression checks. The full text is not needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from audit import read_archive,stats,verify_stats
from scalar import scalar,prefix
from distributions import forecast,scan


class Tests(unittest.TestCase):
    def test_split_and_reorder(self):
        panel,meta=read_archive(None)
        self.assertLess(verify_stats(panel,meta),1e-12)
        with TemporaryDirectory() as tmp:
            parts=[]
            for j,block in enumerate(np.split(panel,7)):
                dst=Path(tmp)/f'loss-{j:02d}.npz'
                np.savez(dst,loss=block)
                parts.append(dst)
            self.assertTrue(np.array_equal(read_archive(parts)[0],panel))
            with self.assertRaises(ValueError):
                read_archive(parts[::-1])
            with self.assertRaises(ValueError):
                read_archive(parts[:6])
            with self.assertRaises(ValueError):
                read_archive(parts[:6]+parts[:1])

    def test_exclude_unknown_follower(self):
        prefix_bytes=bytes(64)
        counts=prefix(prefix_bytes)
        self.assertEqual(sum(v[0] for v in counts.values()),305)
        for k,row in counts.items():
            self.assertEqual(row[0],64-len(k))
            self.assertEqual(scan(prefix_bytes,k)[0],row[0])
        self.assertEqual(scan(bytes(1),bytes(1)).sum(),0.)

    def test_uniform_parent(self):
        pri=np.full((2,256),1/256)
        good=bytes(64)
        wrong=bytes([1])*64
        probs=forecast(pri,bytes(1),good,wrong,np.zeros((2,3)))
        self.assertTrue(np.allclose(probs.sum(2),1))
        self.assertTrue(np.array_equal(probs[:,2],pri))
        self.assertTrue(np.array_equal(probs[:,1],pri))
        self.assertTrue(np.array_equal(probs[:,0],(probs[:,5]+pri)/2))
        self.assertTrue((probs[:,3,0]>probs[:,5,0]).all())
        self.assertTrue((probs[:,5,0]>probs[:,0,0]).all())

    def test_scalar_and_no_lookahead(self):
        table=[[1/256]*256 for _ in range(256)]
        left=prefix(bytes(64))
        right=prefix(bytes([1])*64)
        base=scalar({},table,bytes(321),left,right)
        other=scalar({},table,bytes(129)+bytes([1])*192,left,right)
        self.assertTrue(np.array_equal(base[:128],other[:128]))
        self.assertFalse(np.array_equal(base[128],other[128]))
        self.assertTrue(np.allclose(base[:,4],np.log(256)))

    def test_no_admission_on_ties_or_single_outlier(self):
        a=np.ones((21,128,7))
        self.assertFalse(stats(a)['wrong']['passes'])
        a[0,:,1]=2
        self.assertFalse(stats(a)['wrong']['passes'])
        a[1:16,:,1]=1.0001
        self.assertTrue(stats(a)['wrong']['passes'])


if __name__=='__main__':
    unittest.main()
