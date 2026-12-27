import unittest
from itertools import product
from tempfile import TemporaryDirectory
from .interface import Path,both,ct
from ..direct_poll_native.corpus import frames,rational
from .timing import measure


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.ops,_,_ = both(Path(cls.tmp.name))

    def check_rows(self,x,y,result=0):
        n = len(y)
        for name in ("hia","c","fast_hia","fast_c"):
            output = ct.create_string_buffer(bytes([255])*(n+1),n+1)
            self.assertEqual(self.ops[name](x,len(x),output,n),result)
            self.assertEqual(output.raw,(y if not result else bytes([255])*n)+b"\xff")

    def test_small(self):
        triple = [bytes((c,s,p)) for c in range(3) for s in range(c+1) for p in range(3)]
        rows = [b"".join(v) for v in product(triple,repeat=3)]
        x,y = b"".join(rows),bytes(map(rational,rows))
        self.assertEqual(len(rows),5832)
        self.assertEqual(set(y),set(range(6)))
        self.check_rows(x[:9*4096],y[:4096])
        self.check_rows(x[9*4096:],y[4096:])
        for name in ("hia","c","fast_hia","fast_c"):
            result = ct.create_string_buffer(len(y))
            self.assertEqual(self.ops["drive"](self.ops[name],x,len(x),result,len(y),4096,3),0)
            self.assertEqual(result.raw,y)

    def test_fast(self):
        # Exact alignment at the comparison boundary is impossible since
        # 75+132s is odd and 72d is even.
        for c,s,p in ((0,0,0),(1,0,0),(1,1,0),(68,68,0),(0,0,68),(34,17,34)):
            row = bytes(6)+bytes([c,s,p])
            self.check_rows(row,bytes([rational(row)]))
        for j in (1,4,7):
            row = bytes(j)+bytes([1])+bytes(8-j)
            self.check_rows(row,b"?",101)

    def test_ties(self):
        # Both scores have upper endpoint 28/33, strictly above teacher 2.
        self.check_rows(bytes([2,2,0,22,19,0,0,0,0]),b"\0")
        self.check_rows(bytes([2,2,0,21,18,1,0,0,0]),b"\0")
        self.check_rows(bytes([1,1,1,21,18,1,0,0,0]),b"\3")
        self.check_rows(bytes([1,1,1,22,19,0,0,0,0]),b"\3")

    def test_extreme(self):
        for shift in (0,3,6):
            for sample in ([0,0,68],[68,0,0],[68,68,0],[65,65,3]):
                row = bytes(shift)+bytes(sample)+bytes(6-shift)
                self.check_rows(row,bytes([rational(row)]))

    def test_failure_atomic(self):
        self.check_rows(b"",b"")
        for raw,m in ((b"x",0),(bytes(8),1),(bytes(10),1),(bytes(9*4097),4097)):
            self.check_rows(raw,bytes(m),100)
        for sample in ([69,0,0],[68,69,0],[0,0,255],[1,0,68],[255,255,255]):
            for shift in (0,3,6):
                row = bytes(shift)+bytes(sample)+bytes(6-shift)
                self.check_rows(bytes(4095*9)+row,bytes(4096),101)

    def test_projection(self):
        tape = [(("assign",0,2),None,b""),(("poll",1,2),None,b"\0"),
                (("assign",1,2),None,b""),(("poll",2,2),None,b"\1\1"),
                (("assign",2,2),None,None)]
        rows = list(frames(tape))
        self.assertEqual(rows[0],rows[2])
        self.assertEqual(rows[-1][0],bytes(6)+bytes([1,1,0]))
        x = b"".join(r for r,a in rows)
        y = bytes(a for r,a in rows)
        self.assertEqual(y,bytes(rational(r) for r,a in rows))
        measure(self.ops,x,y,False)
