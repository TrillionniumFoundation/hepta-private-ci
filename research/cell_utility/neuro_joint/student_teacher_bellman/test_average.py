from unittest import TestCase
from . import average as a


class Weighted(TestCase):
    def test_bounds(self):
        s=a.Q(130,129)
        r=a.multipliers(s,128)
        u=a.boundary(s,128)
        for j in range(-128,129):
            self.assertGreaterEqual(a.Q(r[128+j],a.B),s**j)
            if j>=0:
                self.assertGreaterEqual(a.Q(int(u[128+j]),a.S),s**(-j))
            else:
                self.assertEqual(int(u[128+j]),0)

    def test_index(self):
        s=a.Q(5,4)
        x=a.multipliers(s,20)
        A=a.np.array([i/a.B for i in x])
        entries=[dict(info=dict(width=20,side=k),state=a.np.full(41,a.S,dtype=a.np.uint64),
                      power=a.B//100) for k in (75,95)]
        cut=a.proposal(entries,A)
        raw=[max(a.Q(1024*x[20-k],a.B),a.Q(20*x[19+k],a.B)) for k in range(-19,21)]
        self.assertEqual(cut,raw.index(min(raw))-19)

    def test_transitions(self):
        rows=[[75,25]]*8+[[55,45]]*4
        kernel,bias,upper,cap=a.tilt([-1,1],rows,a.Q(11,10),75)
        self.assertLess(cap,1)
        self.assertLess(upper[0],upper[1])
        for i,mass in enumerate(kernel[1].T):
            self.assertGreaterEqual(int(mass.sum())+bias[int(i>=8)],a.S-1)
