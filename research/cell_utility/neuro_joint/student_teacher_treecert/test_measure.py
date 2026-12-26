from unittest import TestCase
from . import measure as m

w,c=m.w,m.c


class TestMeasure(TestCase):
    def test_schedule(self):
        events=list(m.schedule())
        self.assertEqual(len(set(events)),651)
        self.assertEqual([i for i,(_,k,_) in enumerate(events) if k==w.VOID],[0,217,434])
        self.assertEqual(events[-1],(2,71,1))

    def test_projection(self):
        rows=[([(0,1),(3,2)],1),([(84,4)],0)]
        h,b,_=m.unpack(w.pack_stats(rows))
        q=list(range(w.N))
        f=list(range(-42,43))
        raw=c.encode(q,f,28)
        expected=m.residual(h,b,q,f)
        verdict,result=m.compare_answer(raw,w.residual(rows,w.weighted(raw)))
        self.assertEqual(result,expected)
        self.assertFalse(verdict)

    def test_critical(self):
        flat=[0]*w.N
        half=w.S//2
        for offset in (-half+1,0,half-1):
            raw=c.encode(flat,flat[:-1]+[offset],w.P)
            gap=w.S-2*abs(offset)
            for extra in (0,-1):
                values=flat[:-1]+[2*gap+extra-4*offset]
                self.assertEqual(m.compare_answer(raw,values)[0],extra<0)
