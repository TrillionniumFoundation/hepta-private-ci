"""Run all 24 peer processes on generated three-column fixtures, without any archived teacher data."""
from unittest import TestCase

from . import fabric as f
from ..student_teacher_cert import core as c

w=f.w


class TestTree(TestCase):
    def test_cases(self):
        def fixture(k,src):
            return w.FIXTURE.pack(k-1,src,1)+bytes([k+src]+[0]*84+[1])
        blocks={i:b"".join(fixture(i,j) for j in range(3)) for i in range(1,w.DEVICES+1)}
        tree=f.Tree(blocks)
        try:
            zeros=[0]*w.N
            code=c.encode(zeros,zeros,w.P)
            cmd=(w.FORWARD,1,0,w.VOID,w.VOID,0,0)
            state,r,mask=tree.send(cmd,code)
            self.assertEqual((state,mask),("ok",w.FULL))
            self.assertEqual(r[0],-sum(range(1,w.DEVICES+1))*w.S*w.Q)
            route=(w.CACHED,2,0,23,1,24,0)
            state,diff,mask=tree.send(route,b"")
            self.assertEqual((state,mask),("ok",w.bit(24)))
            self.assertEqual(diff[0],49)
            state,total,mask=tree.send((w.COLD,3,0,w.VOID,w.VOID,0,0),b"")
            self.assertEqual(total[0],sum(i*i for i in range(1,w.DEVICES+1)))
            self.assertEqual((state,mask),("ok",w.FULL))
            state,_,mask=tree.send((w.PARTIAL,4,0,17,w.VOID,0,18),code)
            self.assertEqual((state,mask),("partial",w.FULL-w.bit(18)))
            state,_,_=tree.send((w.STALE,5,0,17,w.VOID,0,1),code)
            self.assertEqual(state,"stale")
            self.assertEqual(tree.send(cmd,code)[0],"ok")
            result,_=tree.finish()
        except BaseException:
            tree.abort()
            raise
        self.assertEqual(result["traffic"]["4/swap"]["frames"],8)
        self.assertEqual(result["traffic"]["1/base"]["frames"],96)
        self.assertEqual(result["traffic"]["0/base"]["frames"],24)
