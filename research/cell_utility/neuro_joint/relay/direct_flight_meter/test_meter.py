from io import BytesIO
from unittest import TestCase
from ..direct_flight_511.test_511 import blank
from ..direct_flight_511.register import prices
from .codec import transmit, narrow, read16, eligible
from .counter import Meter,plans,START
from .pool import run


class MeterTests(TestCase):
    def test_width(self):
        for width in (16,32):
            for n in range(385):
                values = {k:(65535 if k == 0 else k) for k in range(n)}
                x,m = transmit(width,143,values)
                self.assertEqual(x,values)
                self.assertLessEqual(m,(2+width//8)*n)
        with self.assertRaises(ValueError):
            narrow({2:65536})
        self.assertTrue(eligible(16,65535) and not eligible(16,65536))
        self.assertTrue(eligible(32,65536))
        blob = narrow({2:1,3:2})
        for raw in (blob[:-1],blob[:1]+b"\xff"+blob[2:]):
            with self.assertRaises(ValueError):
                read16(raw[0],BytesIO(raw[1:]).read)

    def test_counter(self):
        m = Meter(6,42)
        self.assertEqual(m.begin(1,0),{0})
        with self.assertRaises(ValueError):
            m.begin(1,0)
        m.finish(1,1)
        self.assertEqual(m.balance,0)
        with self.assertRaises(ValueError):
            m.begin(1,0)
        self.assertEqual(m.begin(2,0),set())
        with self.assertRaises(ValueError):
            m.finish(2,0,False)
        with self.assertRaises(ValueError):
            m.begin(3,0)

    def test_extremes(self):
        for w,low,high in ((16,7,12),(32,5,8)):
            c = 2+w//8
            paths = plans(START//c)
            self.assertEqual({p[0] for p in paths},set(range(low,high+1)))
            for n,t,r,path in paths:
                f,_ = blank()
                m = Meter(c)
                for j,s in enumerate(path,1):
                    ids = sorted(m.begin(j,0))
                    for i in ids[:s]:
                        f[j][i][j*8+i] = 100
                    m.finish(j,s)
                self.assertLess(m.balance,7*c)
                if (n,t,r,path) in (min(paths),max(paths)):
                    sent,summary = run(f,w,"cycle",False)
                    self.assertEqual(n,summary["counts"][11])
                    self.assertEqual(m.balance,summary["counts"][10])
                    self.assertEqual(r*c,m.balance)

    def test_tied_confirmed(self):
        f,_ = blank()
        f[1][1] = {0:80}
        f[1][2] = {0:80}
        f[2][3] = {0:90,1:65536}
        f[3][3] = {1:65535}
        f[4][3] = {2:70000}
        f[13][3] = {0:99}
        tape,stats = run(f,16,"cycle",True)
        self.assertEqual([stats["counts"][j] for j in (1,2,4,13)],[2,1,1,1])
        self.assertEqual(tape[2][3],{})
        self.assertEqual(tape[3][3],{1:65535})
        self.assertNotIn(2,prices(tape)[13])

    def test_leftover(self):
        f,_ = blank()
        for i in range(8):
            f[1][i] = {i:40}
            f[2][i] = {8+i:30}
        for w in (16,32):
            sent,summary = run(f,w,"cycle",False)
            self.assertEqual(sum(summary["senders"]),12 if w==16 else 8)
            self.assertEqual(summary["counts"][8],336)
            self.assertGreater(summary["counts"][9],0)
            self.assertEqual(summary["stopped"],2 if w == 16 else 1)
            self.assertEqual(len(sent),132)
