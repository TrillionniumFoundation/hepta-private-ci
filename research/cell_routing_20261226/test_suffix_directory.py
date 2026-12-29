import json
from math import fsum
from pathlib import Path
from random import Random
import unittest

from byte_cell import contexts,events,merge,train
from byte_mix import allowed,Head
from suffix_mix import score,prefix_value
from suffix_directory import Directory,include,issue,serve
from suffix_audit import legal


class DirectoryTests(unittest.TestCase):
    def test_unseen_and_removal(self):
        rng = Random(2109)
        words = ["".join(rng.choices("🙂一éabac",k=rng.randrange(7))) for _ in range(40)]
        parts = [train(words[j::4]) for j in range(4)]
        for drop in (None,0,1,2,3):
            keep = [s for j,s in enumerate(parts) if j!=drop]
            pooled = merge(keep)
            for budget in range(len(keep)+1):
                router = Directory(keep,budget)
                for word in words+["β never", "한국"]:
                    for keys,_ in events(word):
                        requested = []
                        def remote(i,packet):
                            requested.append(i)
                            return serve(keep[i],packet)
                        seen = router.rows(keys,remote)
                        self.assertEqual(seen,{k:pooled[k] for k in keys if k in pooled})
                        self.assertEqual(len(set(requested)),len(requested))
                        self.assertLessEqual(len(requested),budget)
                router.summary()

    def test_unknown_frontier(self):
        r = Directory([train(["aa"]),train(["bb"])],1)
        self.assertEqual(set(r.rows(contexts(b"z"),lambda *_:self.fail())),{b""})
        self.assertEqual(r.summary()["calls"],[1,0,0])

    def test_truncated(self):
        cell = train(["a"])
        frame = serve(cell,issue(b"a",1))
        for n in range(1,len(frame)):
            with self.assertRaises(ValueError):
                include({},b"a",1,frame[:n])
        with self.assertRaises(ValueError):
            serve(cell,bytes([1,0]))
        with self.assertRaises(ValueError):
            issue(b"1234567",1)

    def test_likelihood(self):
        h = Head(train(["hello","Good","您好"]))
        for x in ("hello","夏天","고양이","🙂","","b"*950):
            r = score(x,h)
            self.assertLessEqual(r["bits"]["mix"],r["bits"]["old"]+1.+1e-10)
            self.assertLess(r["gap"],1e-8)
            self.assertEqual(score(x,h),r)

    def test_surrogate_prefix_and_mass(self):
        for key in (b"",b"\xed",b"\xee",b"\xf4",b"\xf0",b"\xf0\x90",b"\xe0",b"\xc3"):
            a = allowed(key)
            self.assertEqual(legal(key),a)
            mass = fsum(prefix_value({0:5,68:6,222:4,181:1},a,y) for y in a)
            self.assertAlmostEqual(mass,1.,places=13)
        self.assertNotIn(160,legal(b"\xed"))

    def test_receipt(self):
        file = Path(__file__).with_name("suffix_trial.json")
        r = json.loads(file.read_bytes())
        for t in r["costs"]:
            self.assertEqual(sum(t["calls"]),87627)
            self.assertEqual(sum(t["calls"][t["b"]+1:]),0)
        self.assertFalse(r["settlement"])
        self.assertFalse(r["real_operators"])


if __name__=="__main__":
    unittest.main()
