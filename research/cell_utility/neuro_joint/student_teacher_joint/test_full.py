from bisect import bisect_right
from unittest import TestCase
from . import full as f


class Split(TestCase):
    def test_reference(self):
        rows=[[x*f.law.T//4 for x in v] for v in ([1,0,3],[1,1,2],[3,1,0],[1,2,1])]
        self.assertTrue(all(sum(x)==f.law.T for x in rows))
        p,q,z=f.quantize(rows)
        cuts=f.ladder().tolist()
        out=[[0,0,0] for _ in cuts]
        with f.compiled() as (join,_):
            got=join(p,q,z)
        for left,right in zip(p.tolist(),q.tolist(),strict=True):
            for y in z.tolist():
                a,b=[sum(u*v for u,v in zip(x,y,strict=True))//f.S for x in (left,right)]
                index=bisect_right(cuts,b*f.D//a)-1 if a else len(cuts)-1
                index%=len(cuts)
                out[index][0]+=a
                out[index][1]+=b
                out[index][2]+=1
        self.assertEqual(got,out)
        (x,y),metadata=f.split(out)
        self.assertLessEqual(sum(x.values()),1)
        self.assertLessEqual(sum(y.values()),1)
        self.assertEqual(metadata["kept"]+metadata["discarded"][2],9)

    def test_positive_direction(self):
        for k in (-4096,-655,-1,0,1,333,4096):
            cap=int(f.ladder()[k+f.R])
            self.assertTrue(cap-1<f.D*f.GRID**k<=cap)
