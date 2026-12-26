from unittest import TestCase
from . import search as s

class Reduced(TestCase):
    def test_sizes(self):
        data={i:(i>=8,[1]*64) for i in range(12)}
        for i,width in ((1,1),(2,4)):
            objective,flags,_,constraint,grid=s.prepare(data,[0]*64,i)
            self.assertEqual(len(objective),64*width+6)
            self.assertEqual(flags.sum(),64*width+1)
            self.assertEqual(constraint.A.shape[0],28+64*(width>1))
            self.assertEqual(s.decode(objective,grid),grid[:,0].tolist())

    def test_cost(self):
        old=s.prior.read("fit")["results"]["1024"]["model"]
        self.assertFalse(s.b.inspect(1649,old)[-1])
        self.assertTrue(s.b.inspect(1650,old)[-1])
