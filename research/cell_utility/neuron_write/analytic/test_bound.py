from unittest import TestCase
import numpy as np
from .bound import Table


class Envelope(TestCase):
    def test_distances(self):
        rng = np.random.default_rng(713)
        count,valid,negative = 0,0,0
        for n in (4,14):
            for _ in range(36):
                h = rng.normal(size=(7,n))
                gain = rng.uniform(.7,1.4,size=n)
                bias = rng.normal(0,.6,size=n)
                x = rng.normal(size=(6,n))
                cols = h[:3]*gain
                labels = [0,1,2]
                eps = .03
                def output(raw):
                    centered = raw-raw.mean(axis=-1,keepdims=True)
                    return (centered/np.sqrt((centered**2).mean(axis=-1,keepdims=True)+eps)*gain+bias)@h.T
                table = Table(h,gain,bias,eps,cols,labels)
                index = np.arange(len(x))%3
                a,b,ok = table.bounds(x,output(x),index,0)
                c,d,ok2 = table.bounds(x,output(x),index,2)
                np.testing.assert_array_equal(ok,ok2)
                m,ok3 = table.values(x,output(x),index,2)
                for i,k in enumerate(index):
                    count += 1
                    if not ok[i]:
                        self.assertFalse(ok3[i])
                        self.assertEqual(m[i],0)
                        continue
                    valid += 1
                    negative += int(np.any(table.slope[k]<0))
                    self.assertTrue(0<=a[i]<=c[i]+1.e-11<=d[i]+2.e-11<=b[i]+3.e-11)
                    def margin(z):
                        y = output(x[i]+cols[k]*np.asarray(z)[...,None])
                        target = y[...,k].copy()
                        y[...,k] = -np.inf
                        return target-y.max(axis=-1)
                    self.assertGreaterEqual(min(margin(b[i]),margin(d[i])),1.001-1.e-9)
                    if ok3[i]:
                        self.assertGreaterEqual(margin(float(m[i])),1.001-1.e-9)
                    if c[i]>1.e-8:
                        below = margin(np.linspace(0,c[i]-1.e-8,100))
                        self.assertLess(float(below.max()),1.001+1.e-9)
        self.assertEqual(count,432)
        self.assertGreater(valid,200)
        self.assertGreater(negative,100)

    def test_refuse(self):
        head = np.eye(5)
        cols = np.stack([head[0],-head[0],np.ones(5)])
        t = Table(head,np.ones(5),np.zeros(5),.001,cols,[0,0,0])
        idx = np.arange(3)
        x = np.zeros((3,5))
        values,ok = t.values(x,x,idx,2)
        np.testing.assert_array_equal(ok,[True,False,False])
        self.assertTrue(values[0]>0 and not values[1:].any())
        with self.assertRaises(ValueError):
            t.values(x,x,idx,-1)
        x = np.tile(1.e6*head[1],(3,1))
        z = (x-x.mean(1,keepdims=True))/np.sqrt(x.var(1,keepdims=True)+.001)
        self.assertFalse(t.values(x,z,idx,2)[1].any())
