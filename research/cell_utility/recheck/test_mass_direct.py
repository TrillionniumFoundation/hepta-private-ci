from unittest import TestCase
import numpy as np
from .mass_direct import fit,best,values,kernel,select,configs,targets
from .mass_inputs import admit,N,D


class Direct(TestCase):
    def test_gram(self):
        x = np.column_stack((np.eye(7),np.ones(7)))
        x[0] = x[2]
        y = np.arange(7)%3
        self.assertEqual(len(list(configs())),90)
        for spec in configs():
            k = kernel(x,x,spec[0])
            self.assertGreater(np.linalg.eigvalsh(k).min(),-1e-10)
            fit0 = fit(x,y,spec)
            np.testing.assert_allclose(values(fit0,x)+spec[1]*fit0[1],
                                       targets(y,spec[2]),atol=1.e-11)
        self.assertEqual(best(np.zeros((1,60))).item(),0)

    def test_isolation(self):
        y = np.arange(D)%60
        lang = np.arange(D)%4
        x = np.ones((D,5))
        supports = np.zeros((N,2),dtype=int)
        supports[1:4,1] = [6,7,1]
        rows,_ = admit(y,lang,supports,peers=4,sources=2)
        self.assertEqual(rows.tolist(),[2])
        d = select(x,y,lang,supports)
        self.assertEqual(d["accepted"],3)
        with self.assertRaises(ValueError):
            select(np.ones((D+1,5)),y,lang,supports)
        with self.assertRaises(ValueError):
            kernel(np.zeros((2,5)),x,1)
