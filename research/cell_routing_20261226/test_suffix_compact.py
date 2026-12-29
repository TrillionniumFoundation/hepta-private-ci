import unittest

from suffix_inputs import LANG,body,sha
from suffix_train import put
from suffix_compact import (decode,encode,independent,refine,resolve,rounded,
                            subset,weave)
from suffix_tail import TAG
from suffix_wire_hub import advance


class CheckWire(unittest.TestCase):
    def setUp(self):
        self.versions = ["a","b","c"]
        self.query = dict(rows=[[1,[]],[2,[]]],format=TAG,step=0,batch="b",challenge="q")

    def frames(self):
        result = []
        for i,l in enumerate(LANG):
            tag = dict(count=2,source=l,state=self.versions[i],query=sha(body(self.query)),
                       step=0,batch="b",challenge="q",format=TAG)
            raw = bytearray()
            for y in [i,29]:
                for v in [1,100]+[34 if j==y else 1 for j in range(30)]:
                    put(raw,v)
            result.append(body(tag)+raw)
        return result

    def test_equal_first(self):
        frames = self.frames()
        dense = resolve(frames,self.query,self.versions)
        self.assertEqual(dense,[0,29])
        blocks = weave(list(map(encode,frames)),self.query,self.versions)
        self.assertEqual([independent(r)[30] for r in blocks],[30,29])

    def test_binding(self):
        packed = list(map(encode,self.frames()))
        bad = self.versions[:2]+["old"]
        with self.assertRaises(ValueError):
            weave(packed,self.query,bad)
        with self.assertRaises(ValueError):
            weave(packed[::-1],self.query,self.versions)
        with self.assertRaises(ValueError):
            weave(packed[:2]+[packed[2][:-1]],self.query,self.versions)
        with self.assertRaises(ValueError):
            weave(packed,dict(self.query,step=1),self.versions)
        with self.assertRaises(ValueError):
            decode(self.frames()[1]+b"x")

    def test_subset(self):
        full = self.frames()
        refined = [subset(p,self.query,[0]) for p in full]
        self.assertEqual(resolve(refined,refine(self.query,[0]),self.versions),[0])
        for ids in ([],[1,1],[1,0],[0,2],[-1]):
            with self.assertRaises(ValueError):
                refine(self.query,ids)

    def test_exact_followup(self):
        q = body(self.query)
        state = dict(states=self.versions,request=sha(q),pending=[0],choices=[30,29])
        follow = [subset(p,self.query,[0]) for p in self.frames()]
        nxt,done = advance(self.versions,q,state,follow)
        self.assertEqual(nxt["rows"],[[1,[0]]])
        self.assertEqual(done,[[2,[29]+[255]*7]])
        with self.assertRaises(ValueError):
            advance(self.versions,q,state,[])
        with self.assertRaises(ValueError):
            advance(self.versions,q,state,self.frames())
        with self.assertRaises(ValueError):
            advance(self.versions[::-1],q,state,follow)

    def test_exponent(self):
        for i in (0,1,7,8,23,24,25,31,32,4095):
            for value in (1,127,128,255):
                a = rounded((1,((value+1)*30)<<i,[30*value]+[1]*29))
                self.assertEqual(int.from_bytes(a[:2],"little"),i)
                self.assertEqual(a[2],256*value//(value+1))
        with self.assertRaises(ValueError):
            rounded((1,1<<4097,[1]*30))
        with self.assertRaises(ValueError):
            rounded((1,1,[1]*30))


if __name__=="__main__":
    unittest.main()
