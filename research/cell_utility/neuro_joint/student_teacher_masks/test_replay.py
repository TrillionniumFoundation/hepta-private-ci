from unittest import TestCase
from . import replay as r


class Archive(TestCase):
    def test_subsets(self):
        row=dict(hull=dict(between=[1,3],points=[["0",0],["1",7]]))
        record=dict(controls=[0,15,240,255],results=dict(main=dict(path=row)))
        self.assertEqual(r.menu(record),[0,1,3,7,15,240,255])

    def test_zero(self):
        blank=r.np.zeros((64,48),dtype=r.np.int64)
        path=r.np.array([1]*3+[0]*61,dtype=r.np.uint8)
        actual=path.copy()
        actual[32:36]=[1,3,5,2]
        row=r.response(blank,{0:path,1:actual})[1]
        self.assertEqual((row["bytes"],row["attempts"],row["opportunity"],row["charged"]),(580,1,1,3))

    def test_count(self):
        data=r.np.array([-1,0,0,4,7,7])
        self.assertEqual(r.branch_counts(data),[1,2,0,0,0,1,0,0,2])
