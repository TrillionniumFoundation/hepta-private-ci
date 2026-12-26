from unittest import TestCase
from . import design as d


class Maps(TestCase):
    def test_frontier(self):
        points={(a,b) for a in range(4,17) for b in range(4,17) if d.size(a,b,13)<=1136}
        maximal={z for z in points if not any(z!=q and z[0]<=q[0] and z[1]<=q[1] for q in points)}
        self.assertEqual(set(d.DIM),maximal|{(8,8)})

    def test_packet(self):
        x=[1,2016,2140]
        score=[-4095,4095,0,1]*4
        body=d.encode(x,x,score,13)
        self.assertEqual(len(body),142)
        self.assertEqual(body[0],51)
        self.assertEqual((int.from_bytes(body,"little")>>80)&8191,4097)
        for invalid in ([1,2,2141],[5,5,8]):
            with self.assertRaises(ArithmeticError):
                d.encode(x,invalid,score,13)
        with self.assertRaises(ArithmeticError):
            d.encode(x,x,[-4096]+score[1:],13)

    def test_tilt(self):
        self.assertEqual(d.base(50,13),(d.Q(1025,1024),)*2)
        self.assertEqual(d.base(60,13),(d.Q(2563,2560),d.Q(1281,1280)))

    def test_rows(self):
        table=[[0]*4 for _ in range(2141)]
        for i in range(4):
            table[i][i]=d.c.T
        z=d.distributions(table,[1,2,3],[1,2,3])
        self.assertEqual(len(z),12)
        for k,(good,row) in z.items():
            i,j=map(d.c.SOURCES.index,k.split("_"))
            self.assertEqual(good,i>=2>j)
            self.assertEqual(row[i*4+j],d.c.T**2)
            self.assertEqual(sum(row),d.c.T**2)
