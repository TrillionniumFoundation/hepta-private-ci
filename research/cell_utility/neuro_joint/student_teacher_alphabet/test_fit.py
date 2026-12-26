from unittest import TestCase

from . import fit as f

np = f.np


class Selection(TestCase):
    def test_ties_and_losses(self):
        data = {key:dict(model=dict(cuts=sorted((key,6))),total=value)
                for key,value in [(8,-4),(3,-4),(10,-9)]}
        self.assertEqual(f.cutoff((6,),data),(3,6))

    def test_boundaries(self):
        values=np.array([0,1,2,5,6,9,10,32],dtype=np.uint8)
        self.assertEqual(f.letters(values,(2,6,10)).tolist(),[0,0,1,1,2,2,3,3])

    def test_outputs(self):
        rng=np.random.default_rng(25)
        stops=rng.integers(55,512,size=(3,48,7))
        choice=rng.integers(-1,7,size=(3,48))
        data=f.records(stops,choice)
        for i in range(3):
            for j in range(48):
                arm=choice[i,j]
                self.assertEqual(data[i,j].tolist(),[stops[i,j,arm] if arm>=0 else 0,arm+1])
