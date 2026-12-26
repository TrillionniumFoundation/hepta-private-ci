from unittest import TestCase
from . import upper as a


class Upper(TestCase):
    def test_naive(self):
        laws=a.np.array([[a.U//3+1+j,a.U-(a.U//3)-j] for j in range(12)],dtype=a.np.uint64)
        moves=a.np.array([2,-2],dtype=a.np.int32)
        with a.compiled() as (advance,_):
            for side in (75,95):
                row=a.np.array([1,1,1,a.U,a.U,a.U,a.U],dtype=a.np.uint64)
                for _ in range(10):
                    seq=[1,1]+row.tolist()+[a.U,a.U]
                    expected=[]
                    for pos in range(7):
                        cells=[u*seq[pos+4]+v*seq[pos] for u,v in laws.tolist()]
                        top=max((100-side)*x+side*y for x in cells[:8] for y in cells[8:])
                        top=max(top,100*max(cells[:8] if side==75 else cells[8:]))
                        expected.append(min(a.U,-((-top)//(100*a.U))))
                    advance(side,moves,laws,1,row)
                    self.assertEqual(row.tolist(),expected)
