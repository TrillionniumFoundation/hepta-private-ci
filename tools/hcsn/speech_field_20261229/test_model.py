import unittest
from tempfile import TemporaryDirectory
from .model import native,apply,projections,create,restore,pack,unpack,need,np,Q,Z,BAD,Path

class Field(unittest.TestCase):
    def test_dual(self):
        table,F=projections()
        with TemporaryDirectory() as d:
            p=Path(d)/'branch'
            meta=create(p)
            table2,H=restore(p)
            self.assertTrue(np.array_equal(table,table2))
            self.assertLess(abs(F@H-np.eye(128)).max(),1.e-6)
            self.assertEqual(meta['parameters'],1048576)

    def test_serialization(self):
        a=np.random.default_rng(227).integers(1-Q,Q,(12,128))
        self.assertTrue(np.array_equal(a,unpack(pack(a))))
        with self.assertRaises(ValueError):unpack(np.array([[BAD]]))

    def test_recurrence(self):
        table,F=projections()
        with TemporaryDirectory() as d:
            fn,_=native(Path(d))
            x=np.random.default_rng(330).integers(-32768,32768,(6,4096),dtype='<i2')
            x[0]=0
            x[1]=32767
            x[2]=-32768
            x[3,:4032]=0
            y,last,response=apply(x,table,fn)
            self.assertEqual(response['calls'],6*64*64)
            self.assertTrue(np.array_equal(y[3],last[3]))
            self.assertFalse(np.any(y[0]))
            self.assertLess(abs(y/Q-x.astype(float)@F.T/32768).max(),64./Q)
            self.assertEqual(fn(BAD,0),BAD)
            self.assertEqual(fn(0,BAD),BAD)
            self.assertEqual(fn(BAD-1,BAD-1),BAD)

    def test_time_direction(self):
        table,F=projections()
        self.assertTrue(np.array_equal(F[:,-64:],table[:,-64:]/(1<<32)))
        a=np.array([[255./256,1./256],[0.,31./32]])
        first=table[:,:64].reshape(64,2,64)/(1<<32)
        for _ in range(63):first=a@first
        self.assertLess(abs(first.reshape(128,64)-F[:,:64]).max(),1.e-18)

if __name__=='__main__':unittest.main()
