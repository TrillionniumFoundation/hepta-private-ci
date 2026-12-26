from unittest import TestCase
import numpy as np
from .test_entry import Switch
from .selection import (counts,rank,dictionary,selected,structure,contribution,build,
                        scores,project,steps,history,learn,setup,roll,predict,MODES,compare)


class Select(TestCase):
    def setUp(self):
        self.data = Switch()
        self.data.setUp()
        self.pair = counts(self.data.data,self.data.mat)
        self.order = dictionary(self.pair)

    def test_tie(self):
        self.assertEqual(rank(self.pair,0)[2,:4].tolist(),[2048,2049,2050,2051])
        self.assertEqual(selected(self.order[0],0).size,0)

    def test_exact(self):
        for w in (0,3,9):
            cols = [selected(a,w) for a in self.order]
            d,m = self.data.data,self.data.mat
            u = contribution(d,m,cols)
            coeff,errors = build([u]*3)
            net = cols,coeff
            x,y,o = d
            p,s = history(y,o)
            a = structure(x,p,steps(o)).toarray()
            z = scores(net,project(net,m),x,p,steps(o))
            for j,(mat,r) in enumerate(u):
                f = np.column_stack((m[:,cols[j]].toarray(),a))
                v = f[s==j]
                np.testing.assert_array_equal(mat.toarray(),v.T@v)
                np.testing.assert_array_equal(r,v.T@np.eye(10)[y[s==j]])
                np.testing.assert_allclose(z[:,j],f@coeff[j],atol=1e-10)

    def test_paths(self):
        d,m = self.data.data,self.data.mat
        x,y,o = d
        p,s = history(y,o)
        cols = [selected(a,2) for a in self.order]
        net = cols,build([contribution(d,m,cols)])[0]
        prior = learn(self.pair,"main")
        for mode in MODES:
            networks = dict.fromkeys((0,32,128,256,1024),net)
            spec = setup(mode,networks,m,prior)
            for t in (-5,0,4):
                pred,_ = roll(self.data.base,mode,spec,x,o,t,prior)
                ref = predict(self.data.base,mode,net,x,p,steps(o),s,t,spec[1],prior,spec[2])[0]
                compare(d,ref,pred)
