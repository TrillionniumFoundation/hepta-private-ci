"""Two-round algebra, malformed delivery, withdrawal, and native edge checks."""
import os
import unittest

from collect_inputs import arrays,split
from collect_kernel import COUNT,OFFSET,Kernel,controls
from collect_peer import BYTES,assignment,decode,encode,exchange,members
from collect_stats import ORDER,solve,stats
from three_panel import TEACHERS


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        x,q = arrays()
        # Equal accepted tool masks overlap, one source owns other rows alone.
        scopes = {k:["AB" if (i+2*j)%7<3 else None for i in range(128)]
                  for j,k in enumerate(TEACHERS)}
        _,cls.parts = split(x,q,scopes,"synthetic")
        cls.frames = []
        for part in cls.parts:
            r,scope,values = assignment(part)
            cls.scope = scope
            cls.frames.append(encode(r,0,scope,values))
        cls.kernel = Kernel(os.environ["COLLECT_LIB"])

    def test_native(self):
        self.assertEqual(controls(self.kernel),[16,10,1])
        with self.assertRaises(ValueError):
            self.kernel.add([OFFSET+1]*COUNT,[0]*COUNT)

    def test_levels(self):
        packets = self.frames[:]
        for t in (0,1,2):
            for i,p in enumerate(packets):
                self.assertEqual(len(p),BYTES)
                rows = [r for j,part in enumerate(self.parts) if members(i,t)>>j&1 for r in part["rows"]]
                expected = [stats(rows,*m) for m in ORDER]
                self.assertEqual(expected,decode(p,i,t,self.scope))
            if t<2:
                packets = [exchange(self.kernel,i,t,self.scope,packets[i],packets[i^(1<<t)])[0]
                           for i in range(4)]
        table = decode(packets[0],0,2,self.scope)
        models = [solve(v) for v in table]
        self.assertEqual(models[0][0],models[3][0])
        self.assertLess(models[2][0],models[1][0])
        self.assertEqual(models[1][0],models[4][0])

    def test_fail_closed(self):
        a,b,c,d = self.frames
        for remote in (a,c,d,b[:-1],b+b"\0",b[:108]+bytes([b[108]^1])+b[109:]):
            with self.assertRaises(ValueError):
                exchange(self.kernel,0,0,self.scope,a,remote)
        with self.assertRaises(ValueError):
            exchange(self.kernel,0,1,self.scope,a,c)
        with self.assertRaises(ValueError):
            exchange(self.kernel,0,0,"0"*64,a,b)
        rows = decode(a,0,0,self.scope)
        rows[0][0] = -1
        with self.assertRaises(ValueError):
            encode(0,0,self.scope,rows)
