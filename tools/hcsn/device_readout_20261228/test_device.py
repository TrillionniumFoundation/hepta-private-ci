import unittest
import numpy as np

from .device import CPU,compare,panel_input
from .emit import HEADS,aggregate,install,basis,dig,emit
from .package import package


class Portable(unittest.TestCase):
    def test_block_identity(self):
        c=basis(1024)
        seq=emit('0.1B',c)
        key,w,_ = next(seq)
        self.assertEqual(key,'input_projection')
        self.assertEqual(dig(w),'b01550222376c48164828bad717df5d5cde0f7a10aa9defa58ac224c1c8a452f')
        key,w,_ = next(seq)
        self.assertEqual(key,'blocks.0.drive')
        self.assertEqual(dig(w),'018c3ef84930c3ef062bdcfc4de1a8aef954f4cb9c5ab2808b14071378b7a82c')

    def test_edit(self):
        w=np.zeros((16,16),'<f4')
        install(w,np.tile(np.arange(4,dtype='<f4')[:,None],(1,16)))
        self.assertEqual(w[:,0].tolist(),[0.,0.,1.,-1.,2.,-2.,3.,-3.]*2)
        self.assertEqual(aggregate({'a':'b','c':'d'}),aggregate({'c':'d','a':'b'}))

    def test_protocol(self):
        x,legal=panel_input([[1,0]*8]*8)
        self.assertEqual(x.shape,(8,16,32))
        self.assertFalse(legal[:,::7].any())
        np.testing.assert_allclose(np.sum(x*x,axis=-1),16.,atol=2.e-6)
        with self.assertRaises(ValueError):
            panel_input([[2,0]*8]*8)

    def test_reject_flip(self):
        a={k:np.ones((1,1,4),'<f4') for k in HEADS}
        a['codes']=np.zeros((733,4),'<f4')
        b={k:v.copy() for k,v in a.items()}
        mask=np.ones((1,1,4),bool)
        self.assertTrue(compare(a,b,mask)['passed'])
        b['ACT'][0,0,1]+=1.e-6
        self.assertFalse(compare(a,b,mask)['passed'])

    def test_package(self):
        compile(package({}),'forward_job','exec')
        self.assertEqual(CPU.join(np.ones(1,'<f4'),np.zeros(1,'<f4'),0.)[0],.5)
