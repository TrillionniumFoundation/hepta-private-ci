from unittest import TestCase

from . import device as d
from ..student_teacher_likelihood.test_device import synthetic

np=d.np
RULE=[[4,0,-1,1]]


class Receiver(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=d.compiled()
        cls.model=synthetic(cls.session.__enter__()[0])

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def apply(self,setting,events,lost=None):
        tags=np.array(events,dtype=np.uint8).reshape(-1,1)
        ready=np.ones_like(tags)
        ranks=np.zeros_like(tags,dtype=np.uint16)
        if lost is not None:
            ready[lost]=0
        path,use=d.apply(self.model,setting,ranks,tags,ready)
        if lost is None:
            self.assertEqual(d.reference(self.model,setting,(3-tags[:,0]).tolist()).tolist(),path[:,0].tolist())
            self.assertEqual(use[:,0].tolist(),[2 if k==2 else 0 for k in path[:,0]])
        return path[:,0].tolist(),use[:,0].tolist()

    def test_pending(self):
        for mode in d.MODES[1:]:
            for limit in (2,58,59):
                opts=d.config(RULE,limit,mode,RULE)
                events=[2,2]+[1]*30+[2]*32
                path,_=self.apply(opts,events)
                self.assertEqual(path[:4],[1,3,5,2])
                if limit==59:
                    self.assertEqual(path[32:],[2]+[0]*31)
                elif mode=="unopened":
                    self.assertEqual(path[32:],[0]*32)
                else:
                    self.assertEqual(path[32:],[1,3,5]+[2]*29)

    def test_eligibility(self):
        for mode in d.MODES[1:]:
            opts=d.config(RULE,4,mode,RULE)
            events=[1]*32+[2,3,2]+[3]*29
            path,_=self.apply(opts,events)
            self.assertEqual(path,[1]+[0]*31+[1,3,4,5]+[2]*28)
            for event in (0,32,33,34,35,36):
                plan,answers=self.apply(opts,events,lost=event)
                self.assertEqual(plan[event+1:],[0]*(63-event))
                self.assertEqual(sum(answers),0)

    def test_scope(self):
        with self.assertRaises(ArithmeticError):
            d.config(RULE*7,4,"unopened",RULE*4)
        setting=d.config(RULE,4,"retired",RULE)
        for opts in (setting[:-1],b"\x03"+setting[1:],setting+b"\x00",setting[:8]+b"\x04"+setting[9:]):
            with self.assertRaises(ArithmeticError):
                self.apply(opts,[2]*64)
