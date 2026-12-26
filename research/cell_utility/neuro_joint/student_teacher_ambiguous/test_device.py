from unittest import TestCase

from . import device as d
from ..student_teacher_likelihood.test_device import synthetic

a=d.a


class Local(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=d.compiled()
        cls.model=synthetic(cls.session.__enter__()[0])

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def trial(self,mode,first,second,n,output,missing=None):
        tags=d.np.full((64,1),3,dtype=d.np.uint8)
        tags[n-1]=2
        tags[n]=first
        tags[n+1]=second
        ranks=d.np.zeros_like(tags,dtype=d.np.uint16)
        ready=d.np.ones_like(tags)
        if missing is not None:
            ready[missing]=0
        settings=d.spec([a.Gate(mode,1,-1,1)]*n,5)
        needed,active=d.apply(self.model,settings,ranks,tags,ready)
        expected=[1]*n+output
        self.assertEqual(len(expected),64)
        self.assertEqual(needed[:,0].tolist(),expected)
        self.assertEqual(active[:,0].tolist(),[2 if x==2 else 0 for x in expected])
        if missing is None:
            self.assertEqual(d.reference(self.model,settings,(3-tags[:,0]).tolist()).tolist(),expected)

    def test_cases(self):
        self.trial(a.WINDOW,2,3,1,[3]+[2]*62)
        self.trial(a.WINDOW,3,2,1,[3,4]+[2]*61)
        self.trial(a.WAIT,3,2,1,[3,4]+[0]*61)
        self.trial(a.TWICE,2,2,14,[3,4]+[2]*48)
        self.trial(a.WINDOW,3,2,14,[3,4]+[2]*48)

    def test_missing(self):
        self.trial(a.WINDOW,3,2,1,[3]+[0]*62,1)
        self.trial(a.WINDOW,3,2,1,[3,4]+[0]*61,2)
        with self.assertRaises(ArithmeticError):
            d.spec([a.Gate(a.TWICE)]*15,5)
