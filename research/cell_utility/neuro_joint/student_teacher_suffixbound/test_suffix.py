from unittest import TestCase
from . import suffix as s


class Bounds(TestCase):
    def test_right(self):
        upper=[990*10**15,1010*10**15]
        rate,decay=s.decay(-20,34,upper)
        edge=s.S
        for k in range(16):
            y=s.right(edge,decay)
            for i,v in enumerate(y,1):
                x=20*k+i
                exact=s.BASE**(-x)*s.Q(s.D,min(upper))**k
                self.assertGreaterEqual(s.Q(int(v),s.S),exact)
            edge=s.outer(rate,edge)

    def test_window(self):
        moves=[-2,1,3]
        laws=s.a.kernel(moves,[[1,2,5]]*12)
        rate,fall=s.decay(-2,5,[s.D,s.D])
        row=dict(info=dict(lo=-2,hi=3,bias=[0,0],rate=rate),step=0,edge=s.S,
                 state=s.np.array([s.S],dtype=s.np.uint64),fall=fall,laws=laws)
        with s.p.compiled() as (fn,_):
            for k in range(1,7):
                prior={j-3*(k-1):x for j,x in enumerate(row["state"].tolist())}
                exterior=s.right(row["edge"],fall).tolist()
                prior.update({j+1+2*(k-1):x for j,x in enumerate(exterior)})
                expected=[]
                for j in range(-3*k,2*k+1):
                    total=sum(q*prior.get(j+m,0) for m,q in zip(moves,[1,2,5],strict=True))
                    expected.append(-((-total)//8))
                s.advance(row,fn)
                self.assertEqual(row["state"].tolist(),expected)
