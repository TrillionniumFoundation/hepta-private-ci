from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from byte_cell import ALPHABET,STOP,TOTAL,choose,contexts,generate,merge,prob,remove,train,wire
from byte_decompose import PIN,ROOT,factors
from byte_trial import SIZES


class ByteCell(unittest.TestCase):
    def test_slow_reference(self):
        words=["a", "ab", "bab", "書", "é a", "ab"]
        table=train(words)
        for prefix in (b"",b"a",b"ab",b"abcdefgh",bytes([0xe6,0x9b]),b"xyz"):
            ref=[F(1,257)]*257
            for key in contexts(prefix):
                row=[]
                for text in words:
                    raw=text.encode()
                    for j,y in enumerate((*raw,STOP)):
                        if raw[:j].endswith(key):
                            row.append(y)
                ref=[(row.count(y)+8*p)/(len(row)+8) for y,p in enumerate(ref)]
            self.assertEqual(sum(ref),1)
            for y in ALPHABET:
                self.assertAlmostEqual(prob(table,contexts(prefix),y),float(ref[y]))
                factors(table,contexts(prefix),y)

    def test_removal_and_additivity(self):
        first,second=train(["é","learning",""]),train(["learn","é"])
        all_rows=merge([first,second])
        whole=train(["é","learning","","learn","é"])
        self.assertEqual(all_rows,whole)
        self.assertEqual(remove(all_rows,first),second)
        self.assertEqual(remove(remove(all_rows,second),first),{})
        with self.assertRaises(ValueError):
            remove(first,whole)
        self.assertEqual(wire(all_rows),wire(whole))
        self.assertEqual(all_rows[b""][STOP],5)
        self.assertEqual(all_rows[b""][TOTAL],len("élearninglearné".encode())+5)

    def test_dispatch_and_sampling(self):
        shards=list(map(train,[["am"],["sa"],["sa"],["x"]]))
        self.assertEqual(choose(shards,contexts(b"sa")),(1,2))
        self.assertEqual(choose(shards,contexts(b"x")),(0,3))
        self.assertEqual(choose(shards,contexts(b"")),(0,1))
        self.assertEqual(generate(merge(shards),[],16,16),generate(merge(shards),[],16,16))

    def test_no_unseen_credit(self):
        p=[]
        for n in SIZES:
            table=train(["a"]*n)
            bits,root,extra,gain=factors(table,contexts(b"a"),201)
            self.assertGreater(root,0)
            self.assertGreater(extra,0)
            self.assertEqual(gain,0)
            p.append(bits)
        self.assertEqual(p,sorted(set(p)))

    def test_report(self):
        raw=(ROOT/"byte_report.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),PIN)
        r=json.loads(raw)
        for g in ("seen","new"):
            for kind in ("all","clean"):
                row=r["routing"][kind][g]
                self.assertEqual(sum(row["pairs"]),row["symbols"])
                self.assertEqual(row["wins"]+row["losses"]+row["ties"],232)
        self.assertEqual(r["vacant"],wire({}))
        self.assertFalse(any(any(d.values()) for d in r["gates"].values()))
        self.assertEqual(r["draws"]["count"],512)
        self.assertEqual(r["draws"]["finished"],502)
        self.assertEqual(r["draws"]["decoded"],492)
        self.assertEqual(r["draws"]["distinct_novel"],469)


if __name__=="__main__":
    unittest.main()
