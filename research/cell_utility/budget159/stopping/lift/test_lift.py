from unittest import TestCase,skipUnless
from importlib.util import find_spec
import numpy as np
from ..gradient.test_gradient import batches
from .run import support,choice,f


@skipUnless(find_spec("torch"),"requires CPU Torch")
class Lift(TestCase):
    def test_planes(self):
        import torch as t
        random = np.random.default_rng(19)
        inputs = [f.dense(batches())]
        for n in (1,2,13,37):
            inputs.append((random.dirichlet(np.ones(n),size=9),np.arange(n,dtype=float)-1.,random.random(9)))
        for data in inputs:
            m,r,c = data
            explicit = np.array([[p@r-u/100+v/4-5*p@np.maximum(v-r,0) for v in r]
                                  for p,u in zip(m,c)])
            truth = f.pure(*data)
            for flag in (False,True):
                planes = support(*f.tensor(data),flag)
                np.testing.assert_allclose(planes.numpy().max(axis=1),truth,rtol=0,atol=2e-13)
                if flag:
                    np.testing.assert_allclose(planes.numpy(),explicit,rtol=0,atol=2e-13)
                for bp in (False,True):
                    self.assertEqual(choice(t,planes,bp)[0],truth.argmax())

    def test_centered_gradient(self):
        import torch as t
        table = t.tensor([[1.,2.,3.],[3.,0.,0.]],dtype=t.float64)
        for flag in (False,True):
            self.assertEqual(choice(t,table,flag),(0,2))
