from itertools import product
from math import fsum
from random import Random
import unittest

from utf8_content import LETTERS,STOP,encode,train
from utf8_equal import paired,prefixes
from utf8_guard import Head
from utf8_route_live import evaluate
from utf8_suffix import Cell,JOINED,calculate,discount,events,fingerprint,lengths,table


class Balanced(unittest.TestCase):
    def test_exact(self):
        cases=[["abc", "🎲xy","汉语"],["ддд", "中文","오"],["😃", "q","hey"]]
        for x,y in product(cases,repeat=2):
            def attainable(words):
                return set(map(sum,product(*map(prefixes,words))))
            common=attainable(x)&attainable(y)
            if not common:
                self.assertRaises(ValueError,paired,x,y)
                continue
            for w,t in zip((x,y),paired(x,y),strict=True):
                self.assertTrue(all(b and a.startswith(b) for a,b in zip(w,t,strict=True)))
                self.assertEqual(sum(len(v.encode()) for v in t),max(common))
        self.assertRaises(ValueError,paired,["x"],["🍎"])
        self.assertRaises(ValueError,paired,["x"],[""])
        self.assertRaises(ValueError,paired,[],[])

    def test_measure(self):
        w=["a", "ä", "q정り 🔩", "站","أسبوع"]
        t=table(w)
        h=Head(train(encode(w)))
        self.assertEqual(fingerprint(t)["counts"],sum(min(i+1,5)for s in w for i in range(len(s.encode()))))
        for word in w+["🪝","읽기","Été","🌎"]:
            for slot,x,keys in events(word):
                pdf=[discount(t,keys,y,h.trained(slot,y)[0])for y in LETTERS[slot[0]] if y!=STOP]
                self.assertGreater(min(pdf),0.)
                self.assertAlmostEqual(fsum(pdf),1.,places=13)

    def test_real_sparse_matches_replay(self):
        rng=Random(613)
        def text():
            return "".join(rng.choices("erα요ق語hi🌊",k=12))
        def net(i):
            w=[text() for _ in range(12)]
            return Cell(train(encode(w)),table(w))
        cells=[net(i) for i in range(28)]
        chosen=[cells[j] for j in JOINED]
        for word in ["x","一", "çé ééé", "世🙂🦐", "仮名", "aa𐀀aé🍕","abcdefg","abcdefgh","abcdefghi",
                     *[text() for _ in range(15)]]:
            n,c,peers=calculate(cells,word,-1)
            for prune in (True,False):
                loss,pairs,calls=evaluate(chosen,word,prune)
                self.assertEqual(loss,c["sparse" if prune else "hnew"])
                self.assertEqual(pairs,peers)
                self.assertEqual(calls,lengths(n)[int(not prune)])
        for s in ["x","超长字符串","a","éééé","🙂🙂🙂"]:
            start="first888"
            self.assertEqual(evaluate(chosen,start+s)[1],evaluate(chosen,start)[1])

    def test_tie(self):
        words=["same"]
        cells=[Cell(train(encode(words)),table(words))]*10
        self.assertEqual(evaluate(cells,"12345678+")[1],(0,1))
        self.assertRaises(ValueError,evaluate,cells[1:],"short")
