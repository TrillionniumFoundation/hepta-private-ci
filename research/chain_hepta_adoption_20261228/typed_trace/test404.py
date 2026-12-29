"""Synthetic positive checks with no dependence on the archived receipts or private sources."""
import itertools,runpy,unittest
from pathlib import Path
from io import BytesIO
m=runpy.run_path(str(Path(__file__).with_name("reuse404.py")))
s=m["store"]
def frame(ids,seq):
    head=b"HTE5\1"+bytes(256)+seq.to_bytes(8,"big")*2+(256).to_bytes(8,"big")
    return head+b"".join(k.to_bytes(26,"big") for k in ids)+bytes([seq])*32
def histories():
    origin=[0]*256
    unique=list(range(256))
    for count,stride in [(0,1),(1,1),(15,2),(16,2),(17,2),(32,7),(128,2),(255,1),(256,1)]:
        row=origin.copy()
        for i in range(count):row[i*stride]=i%5+1
        yield [frame(x,j+1) for j,x in enumerate([origin,row,row,unique])]

class Positive(unittest.TestCase):
    def test_word_sizes(self):
        for count in (1,2,3,4,7,8,16,17,63,127,128,129,255,256):
            for n in {count,256}:
                rows=tuple((i%count).to_bytes(26,"big") for i in range(n))
                self.assertEqual(s["unpack_rows"](s["dictionary"](rows),n,True),rows)
    def test_ranges(self):
        for ids in [[0],[255],list(range(256)),list(range(0,30,2)),list(range(0,32,2)),list(range(1,256,2))]:
            self.assertEqual(s["unmap"](s["map_bytes"](ids)+b"trailing"),(ids,b"trailing"))
    def test_each_encoding(self):
        modes=set()
        for frames in histories():
            for a,b in zip(frames,frames[1:]):
                for rec in s["options"](b,a,True):
                    base=s["options"](a,None,False)[0]
                    blob=s["serialize"](b"fixed",[base,rec])
                    header,got,dep,size,charged=s["read_file"](BytesIO(blob),1)
                    modes.add(rec[0])
                    self.assertEqual(got,b)
                    self.assertEqual(dep,int(rec[0]>=2))
                    self.assertEqual(charged,15+size+4*(dep+1))
        self.assertEqual(modes,set(range(5)))
    def test_small_optima(self):
        for frames in histories():
            for bound,coded in itertools.product(range(4),[False,True]):
                seq=s["select"](frames,bound,coded)
                (target,tot,ids),_=m["enumeration"](frames,bound,coded)
                self.assertEqual((sum(map(len,seq)),tuple(r[0] for r in seq)),(target,ids))
                archive=s["encode"](b"fixed",frames,bound,coded)
                depth=0
                for j in [3,0,2,1]:
                    head,got,d,span=s["read"](archive,j)
                    self.assertEqual(got,frames[j])
                    self.assertLessEqual(d,bound)
                    depth+=d
                self.assertEqual(depth,tot)
if __name__=="__main__":unittest.main()
