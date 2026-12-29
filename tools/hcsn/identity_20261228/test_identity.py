"""Generated edge cases. No evaluation corpus or example labels."""
import unittest
import numpy as np
from .identity import (N,Q,UNIT,WIDTHS,authored,pack,head,unpack_sparse,variants)
from .score import ceiling,paired,split


class IdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Weak 0 and strong 1 share a writer. 2 has the same numerical
        # coefficient as 0 but a different writer. 3 has two words.
        w = np.zeros((61,N,4),dtype='<f4')
        w[1,0,0] = .5
        w[1,1,0] = 1
        w[2,2,0] = .5
        w[2,3,0] = .5
        w[2,4,1] = -3
        w[60,-1,3] = .5
        w[60,-2,3] = 1
        vocab = list(map(str,range(N)))
        vocab[3] = 'multi word'
        cls.v = w.sum(0)
        cls.meta = authored(vocab,w,cls.v)

    def variants(self,seq):
        return variants(pack(seq,self.v,40,'sparse'),self.v,self.meta)

    def test_distinguishes_equal_mass(self):
        a,b = self.variants(((0,0),(1,1))),self.variants(((1,1),(2,0)))
        for index in (0,2,3):
            np.testing.assert_array_equal(a[index],b[index])
        self.assertEqual(a[1][0,0],.5)
        self.assertEqual(b[1][0,0],0)

    def test_no_self_support(self):
        self.assertEqual(self.variants(((0,0),(0,2)))[1].sum(),0)
        self.assertEqual(self.variants(((3,0),))[1].sum(),.5)
        self.assertEqual(self.variants(((4,0),))[1].sum(),-3)
        self.assertEqual(self.variants(((N-2,0),(N-1,2)))[1].sum(),1.5)
        self.assertEqual(self.variants(())[1].sum(),0)

    def test_roundtrip_and_overflow(self):
        for w in WIDTHS:
            seq = tuple(divmod(k,3) for k in range(w-12))
            code = pack(seq,self.v,w,'sparse')
            self.assertEqual(unpack_sparse(code,self.v)[0],seq)
            code = pack(seq+((N-1,2),),self.v,w,'sparse')
            self.assertIsNone(unpack_sparse(code,self.v)[0])
            base,route,_,static = variants(code,self.v,self.meta)
            np.testing.assert_array_equal(route,base)
            np.testing.assert_array_equal(static,base)

    def test_reject_invalid_input(self):
        for seq in (((1,1),(0,0)),((0,0),(0,0)),((N,0),),((0,3),),((False,0),)):
            with self.assertRaises(ValueError):
                pack(seq,self.v,40,'sparse')
        for index,value in ((0,1),(12,0),(13,1),(14,UNIT),(15,Q+1),(12,-UNIT)):
            code = pack(((1,1),),self.v,40,'sparse')
            code[index] = value
            with self.assertRaises(ValueError):
                unpack_sparse(code,self.v)

    def test_sum_and_bucket(self):
        seq = tuple(divmod(k,3) for k in range(3*N))
        for w in WIDTHS:
            u = pack(seq,self.v,w,'bucket')
            np.testing.assert_array_equal(head(u),head(pack(seq,self.v,w,'sparse')))
            self.assertEqual(int(u[12:].sum()),3*N*UNIT)

    def test_group_statistics(self):
        counts = np.eye(5,dtype='i8')
        counts[0,0] = 3
        key = np.array([0,0,1,2,3])
        result = ceiling(key,counts)
        self.assertEqual(result['forced_errors'],1)
        self.assertEqual(result['optimistic_macro_recall'],.8)
        base = np.array([0,0,2,0,0])
        edited = np.array([0,1,2,0,4])
        self.assertEqual(paired(base,edited,counts)['net'],2)
        self.assertEqual(split(key,edited,counts)['split_groups'],1)


if __name__=='__main__':
    unittest.main()
