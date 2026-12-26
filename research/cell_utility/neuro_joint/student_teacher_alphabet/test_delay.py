from unittest import TestCase

from . import evaluate as f

np=f.np


class Delay(TestCase):
    def test_arrivals(self):
        tape=np.zeros((128,48),dtype=np.int64)
        tape[:,0]=33
        tape[:,1]=159
        tape[:,2]=511
        for batch in f.BATCHES:
            real,stats=f.delayed(tape,batch)
            self.assertTrue((real[:,1:]==tape[:,1:]).all())
            self.assertEqual(int(real[0,0]),max(33,32+batch-1))
            self.assertEqual(int(real[-1,0]),33)
            self.assertEqual(stats["opportunities_lost"],128//batch*sum(max(0,k-1) for k in range(batch)))
            for i in range(128):
                for j in range(4):
                    arrival=i+32
                    ready=arrival+(batch-1-i%batch)
                    trigger=i+tape[i,j]
                    expected=max(ready,trigger)-i if tape[i,j]>0 else 0
                    self.assertEqual(expected,real[i,j])
        self.assertRaises(ArithmeticError,f.delayed,tape[:-1],128)

    def test_no_overlap(self):
        assigned=[]
        for name,category,left,right,start in f.t.slices():
            self.assertEqual(start,len(assigned))
            self.assertEqual(start%128,0)
            assigned.extend((category,k) for k in range(left,right))
        self.assertEqual(assigned,[(key,j) for key,n in f.g.PANEL.items() for j in range(n)])
        self.assertEqual(len(set(assigned)),len(assigned))
