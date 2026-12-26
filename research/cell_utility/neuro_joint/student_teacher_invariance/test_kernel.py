from itertools import product
from math import comb
from unittest import TestCase
from . import kernel as k


class Prefix(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env=k.compiled()
        cls.fn,_=cls.env.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.env.__exit__(None,None,None)

    def test_paths(self):
        row=k.np.asarray([[(t+j)%4 for j in range(5)] for t in range(132)],dtype=k.np.uint16)
        n=4
        actual,_=k.extract(self.fn,row,n)
        reference={v:0 for v in k.states(n)}
        for x in product(range(5),repeat=n):
            hist=tuple(x.count(j) for j in range(5))
            for actor in range(132):
                amount=1
                for j in x:
                    amount*=int(row[actor,j])
                    actor=(actor+1+(6 if j==4 else j))%132
                reference[hist]+=amount
        self.assertEqual(list(reference.values()),actual)

    def test_zeros(self):
        for code in (0,4):
            weights=k.np.zeros((132,5),dtype=k.np.uint16)
            weights[:,code]=6150
            values,_=k.extract(self.fn,weights,5)
            self.assertEqual(sum(values),132*6150**5)
            self.assertEqual(max(values),sum(values))

    def test_peers(self):
        row=k.peers([1,2,3,4],10,n=7)
        self.assertEqual(len(row),comb(10,3))
        self.assertLessEqual(k.SCALE-sum(row),len(row)+28)

    def test_discrete(self):
        projection,law=k.public()
        for size in range(1,4):
            terms=k.terms(projection,size)
            values,_=k.extract(self.fn,terms,4)
            for z in (0,1,39,95):
                x,h=k.evaluate(values,k.factors(size,z),k.states(4),4)
                expected=k.previous.bit.histogram(law[(size-1)*96+z].tolist(),k.D,4)
                self.assertEqual(sum(x),132*k.D**4)
                self.assertEqual(h,expected)
