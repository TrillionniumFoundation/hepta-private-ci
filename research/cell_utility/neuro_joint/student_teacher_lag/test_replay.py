from unittest import TestCase
from . import replay as x
from ..student_teacher_likelihood.test_device import synthetic


class EarlyStop(TestCase):
    def test_emptying(self):
        np=x.np
        tags=np.full((64,1),3,dtype=np.uint8)
        tags[:2]=2
        tags[2]=1
        ranks=np.zeros_like(tags,dtype=np.uint16)
        opt=x.d.config([(2,1,0,0)],1,6)
        with x.d.compiled() as (kernel,_):
            model=synthetic(kernel)
            needs,active=x.d.apply(model,opt,ranks,tags,np.ones_like(tags))
        self.assertEqual(needs[:,0].tolist(),[1,3]+[5]*6+[2]+[0]*55)
        self.assertEqual(int(active.sum()),2)
        self.assertEqual(x.usage(needs[:,0])["wire"],9*145)
