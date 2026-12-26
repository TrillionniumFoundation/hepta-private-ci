from unittest import TestCase

from . import device as a
from ..student_teacher_likelihood.test_device import synthetic


class Gates(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=a.compiled()
        cls.model=synthetic(cls.session.__enter__()[0])

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def trial(self,first,rule,expected,missing=False):
        tags=a.np.full((64,1),3,dtype=a.np.uint8)
        tags[first-1]=2
        ranks=a.np.zeros_like(tags,dtype=a.np.uint16)
        ready=a.np.ones_like(tags)
        if missing:
            ready[first]=0
        cfg=a.spec(1,rule,8,True)
        needs,actions=a.apply(self.model,cfg,ranks,tags,ready)
        target=expected+[0]*(64-len(expected))
        self.assertEqual(needs[:,0].tolist(),target)
        self.assertEqual(actions[:,0].tolist(),[2 if x==2 else 0 for x in target])
        if not missing:
            self.assertEqual(a.reference(self.model,cfg,(3-tags[:,0]).tolist()).tolist(),target)

    def test_time(self):
        table=[-3,0,1,3]
        self.trial(1,table,[1]+[2]*8)
        self.trial(2,table,[1,1,3]+[2]*8)
        self.trial(2,table,[1,1,3],True)
        self.trial(3,table,[1,1,1,3])
        self.trial(4,table,[1]*4)

    def test_final(self):
        self.trial(16,[0]*15+[-3],[1]*16+[2]*8)
        self.trial(15,[0]*15+[3],[1]*15+[3]+[2]*8)
        self.trial(16,[0]*15,[1]*15)
        with self.assertRaises(ArithmeticError):
            a.spec(1,[0]*16,8)
