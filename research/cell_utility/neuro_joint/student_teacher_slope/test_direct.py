from unittest import TestCase
from . import direct as d


class Timing(TestCase):
    def test_order(self):
        positions=d.indices()
        self.assertEqual(d.np.flatnonzero(~positions.any(axis=0)).tolist(),[0])
        for u in range(34256):
            y,k=d.g.params(u)
            self.assertEqual(positions[:,u].tolist(),
                             [min(2140,max(0,y+1605+(t-4)*k)) for t in range(1,8)])

    def test_each_time(self):
        k=d.K
        level=bytes(k)+bytes([1])+bytes([2])*k
        table=level*16+bytes(k+1)+bytes([2])*k
        rows=[]
        for x in (-72,0,1,1070):
            v=[0]*(4*k+1)
            v[2*k+x]=d.m.T
            rows.append(v)
        source=d.tensors(rows)
        with d.compiled() as (fn,_):
            for t in range(7):
                layers,lost=d.read(fn,table,source,[1]*t+[0]*(7-t))
                self.assertEqual(lost,0)
                self.assertEqual(layers[:,-1].tolist(),[int(t==i)*d.U for i in range(7)])
                self.assertEqual(layers[t,3*k-73:3*k-71].tolist(),[0,d.U])
