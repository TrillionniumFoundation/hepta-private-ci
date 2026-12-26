from unittest import TestCase

from . import audit as b

s=b.s


class Actual(TestCase):
    def test_witness(self):
        digest = "15f635ac5eb1dd097611e476606f8de9a56dfe4eb111beec4e51432cb0ffbd16"
        ids=s.teacher_rows(digest)
        self.assertEqual(len(ids),132)
        result=s.witness(ids,[0]*512,244,53649,42960)
        self.assertGreater(result["first"][1],32)
        self.assertLess(result["first"][1],512)
        self.assertEqual(result["first"][0],0)
        self.assertRaises(ArithmeticError,s.teacher_rows,digest[::-1])

    def test_change(self):
        low=[9660,870,630,0]
        factor=1<<64
        high=[v*factor-1000 if v else 0 for v in low]
        high[-1]=0
        limits=[630*factor-500,630*factor,800*factor]
        old=dict(prices=b.p.summarize(b.np.array([3,2,2],dtype="<i4")),ambiguous=1,never=1)
        info,tables=s.changes(low,high,limits,old)
        self.assertEqual(info["updated"],1)
        self.assertEqual(info["largest_change"],1)
        self.assertEqual(tables[1],[2,2,2])
