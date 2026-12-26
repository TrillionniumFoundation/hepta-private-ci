from types import SimpleNamespace
from unittest import TestCase
from . import draw as d

np=d.np


class Simulated(TestCase):
    def test_boundary(self):
        den,cuts=d.thresholds([1,2,3,4])
        point=cuts[0]
        value,rem=point
        self.assertNotEqual(rem,0)
        words=iter([rem*d.U//den,0,d.U-1])
        source=SimpleNamespace(bit_generator=SimpleNamespace(random_raw=lambda:next(words)))
        probe=np.array([[value-1,value],[value,value+1]],dtype=np.uint64)
        result,ties=d.below(source,probe,den,point)
        self.assertEqual(ties,2)
        self.assertEqual(result.tolist(),[[True,True],[False,False]])
        self.assertFalse(d.tail_bit(source,0,den))

    def test_exact(self):
        den,cuts=d.thresholds([1]*4)
        edge=cuts[0]
        low,n=d.below(None,np.array([d.U//4,d.U//4-1],dtype=np.uint64),den,edge)
        self.assertEqual(n,1)
        self.assertEqual(low.tolist(),[False,True])

    def test_all_ranks(self):
        for n,states in ((32,d.k.states(32)),(47,d.k.previous.states(47))):
            totals=np.cumsum(states,axis=1).T[:-1]
            keys=d.ranks(totals,n)
            self.assertEqual(keys.tolist(),list(range(len(states))))

    def test_fixed_fixture(self):
        seed=list(range(8))
        inputs=[d.rng(seed,name,j,k).bit_generator.random_raw() for name in d.KINDS for j in (0,1,255) for k in range(5)]
        self.assertEqual(len(inputs),len(set(inputs)))
        for name in d.KINDS:
            population=d.population(d.rng(seed,name,0,0),name,6144)
            self.assertEqual(population.dtype,np.int32)
            self.assertEqual(len(np.unique(population)),96 if name==d.KINDS[0] else 288)
