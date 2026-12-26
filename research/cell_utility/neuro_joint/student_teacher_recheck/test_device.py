from unittest import TestCase

from . import device as d
from ..student_teacher_likelihood.test_device import synthetic

np=d.np


class Control(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=d.compiled()
        cls.model=synthetic(cls.session.__enter__()[0])

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def test_second(self):
        tags=np.full((64,1),3,dtype=np.uint8)
        tags[0]=2
        ranks=np.zeros(tags.shape,dtype=np.uint16)
        for h,row in ((None,[1]+[2]*63),(0,[1,3]+[2]*62),(1,[1,3]+[0]*62)):
            opts=d.spec(1,1,h,8)
            needs,actions=d.apply(self.model,opts,ranks,tags,np.ones_like(tags))
            self.assertEqual(needs[:,0].tolist(),row)
            self.assertTrue((actions==np.where(needs==2,2,0)).all())
            self.assertEqual(d.reference(self.model,opts,[1]+[0]*63).tolist(),row)

    def test_last(self):
        tags=np.full((64,1),3,dtype=np.uint8)
        tags[14:16]=2
        ranks=np.zeros(tags.shape,dtype=np.uint16)
        ready=np.ones_like(tags)
        opts=d.spec(1,15,1,8,True)
        expected=[1]*15+[3]+[2]*8+[0]*40
        needs,actions=d.apply(self.model,opts,ranks,tags,ready)
        self.assertEqual(needs[:,0].tolist(),expected)
        self.assertEqual(int((actions==2).sum()),8)
        ready[15]=0
        needs,actions=d.apply(self.model,opts,ranks,tags,ready)
        self.assertEqual(needs[:,0].tolist(),expected[:16]+[0]*48)
        self.assertTrue((actions==0).all())
        with self.assertRaises(ArithmeticError):
            d.spec(1,16,0,8)

    def test_stop(self):
        tags=np.full((64,1),3,dtype=np.uint8)
        tags[4]=2
        ranks=np.zeros(tags.shape,dtype=np.uint16)
        ready=np.ones_like(tags)
        needs,actions=d.apply(self.model,d.spec(1,4,1,6),ranks,tags,ready)
        self.assertEqual(needs[:,0].tolist(),[1]*4+[0]*60)
        self.assertTrue((actions==0).all())
