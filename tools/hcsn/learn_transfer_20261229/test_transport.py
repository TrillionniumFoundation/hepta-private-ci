"""Numerical and identity mutations of the published transfer evidence."""
from copy import deepcopy
import json
import math
import unittest
from audit import validate
from transport import OUT,check,np


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((OUT/'RESULT.json').read_bytes())
        validate(cls.data)

    def test_cross_width_identity(self):
        data=deepcopy(self.data)
        data['sizes']['1B']['hashes']['beta']='0'*64
        with self.assertRaisesRegex(ValueError,'common beta'):validate(data)

    def test_parent_and_width(self):
        data=deepcopy(self.data)
        data['sizes']['1B']['parent']['full_forward_sha256']='1'*64
        with self.assertRaisesRegex(ValueError,'stream'):validate(data)
        data=deepcopy(self.data)
        data['sizes']['0.5B']['width']=2560
        with self.assertRaisesRegex(ValueError,'shape'):validate(data)

    def test_energy(self):
        data=deepcopy(self.data)
        data['sizes']['0.1B']['energy_error']=1.e-6
        with self.assertRaisesRegex(ValueError,'energy'):validate(data)

    def test_restore_and_prefix(self):
        data=deepcopy(self.data)
        data['sizes']['1B']['hia']['restored']=83
        with self.assertRaisesRegex(ValueError,'native'):validate(data)
        data=deepcopy(self.data)
        data['sizes']['0.1B']['archived_reset_peak']=1.e-3
        with self.assertRaisesRegex(ValueError,'anchor'):validate(data)

    def test_no_qualification(self):
        data=deepcopy(self.data)
        data['scored_as_new_data']=True
        with self.assertRaisesRegex(ValueError,'scope'):validate(data)

    def test_export(self):
        from materialize import address
        data=json.loads((OUT/'EXPORT.json').read_bytes())
        self.assertEqual(address(64,6,'cnt','physical'),(2,2,34))
        with self.assertRaisesRegex(ValueError,'outside'):address(100,6,'cnt','physical')
        for k,v in data.items():
            source=self.data['sizes'][k]
            self.assertEqual(v['hash_all'],source['hashes']['rows'])
            self.assertEqual(v['indices'],[2,2,34])
            self.assertEqual(v['one_row_bytes'],4*(source['width']+1))
            self.assertEqual(len(v['row']),64)

    def test_scale_law(self):
        rng=np.random.default_rng(1992)
        p=rng.uniform(.1,.9,(31,12))
        q=rng.dirichlet(np.ones(12),size=31)
        beta=rng.uniform(-.03,.03,(31,8))
        coords=rng.uniform(-1.,1.,(31,8))
        wanted=np.sum(p*q,axis=1)+np.sum(coords*beta,axis=1)
        for n in (1024,2048,2560):
            L=math.sqrt(n)/8
            # Test a separate orthogonal frame, not the DCT basis in the model.
            v=np.zeros((31,n))
            v[:,:12]=(2*p-1)*L
            v[:,12:20]=L*coords
            order=rng.permutation(n)
            h=v[:,order]
            W=np.zeros_like(v)
            W[:,:12]=q/(2*L)
            W[:,12:20]=beta/L
            actual=np.sum(W[:,order].astype('<f4')*h,axis=1)+.5
            self.assertLess(float(max(abs(wanted-actual))),1e-7)


if __name__=='__main__':
    unittest.main()
