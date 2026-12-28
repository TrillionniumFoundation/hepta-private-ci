from fractions import Fraction
from itertools import permutations
from math import fsum,isclose
import json
import unittest

from hazard import (BASE,EMPTY,PRIORS,boundaries,channels,combine,content,draw,
                    offsets,previous,readout,remove,score,train,valid)
from hazard_input import PREVIOUS
from hazard_trial import EIGHTH,HISTORY,ROOT
from massive_data import checked
from massive_panel import digest


class Hazard(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(list(boundaries("字 。")),[(0,0,0,0),(1,3,3,0),(2,4,1,0),(3,7,2,1)])
        self.assertEqual(list(boundaries("")),[(0,0,0,1)])
        self.assertEqual(offsets(60,1200,3),(126,254))
        self.assertEqual(previous("？"),2)
        for prefix in ("","x","补","🪐\t","を。"):
            one=tuple(boundaries(prefix))[-1]
            follow=tuple(boundaries(prefix+"😀"))[-2]
            self.assertEqual(one[:-1],follow[:-1])

    def test_order_revocation(self):
        words=[["a","bc"],["文","字"],["", "¿Hola?"],["책","작가"," \t"]]
        all_state=train(sum(words,[]))
        self.assertEqual(combine([]),EMPTY)
        for order in permutations(words):
            self.assertEqual(combine(map(train,order)),all_state)
            self.assertEqual(remove(all_state,train(order[0])),train(sum(order[1:],[])))
        with self.assertRaises(ValueError):
            remove(EMPTY,all_state)
        for part in ((True,),(-1,),(0,1),(1,), (1.,)):
            with self.assertRaises(ValueError):
                valid(part+EMPTY[len(part):])
        with self.assertRaises(ValueError):
            valid(EMPTY[:-1])

    def test_exact(self):
        state=train(["","xy"])
        h=readout(state)
        self.assertEqual(state[:8],(2,1,0,0,0,0,2,1))
        # Round after each operation. The rational expression rounded only once
        # differs by one binary64 unit on this tiny case.
        g=float(Fraction(3,28))
        top=float(1+16*Fraction(g))
        self.assertEqual(h[0],float(Fraction(top)/18))
        self.assertEqual(h[0].hex(),"0x1.34d34d34d34d4p-3")
        self.assertEqual(h[64],h[0])
        self.assertTrue(all(p==BASE for p in readout(EMPTY)))
        for s in ("","word", "跨域","Hi! 👏","😀"*150):
            r=score(s,readout(EMPTY),content(s))
            self.assertAlmostEqual(r["bits"]["a"],r["bits"]["l"])

    def test_product_identity(self):
        model=readout(train(["a","word!!","和。","🪐","x"]))
        for word in (" ","あ","hello世界","👋 "*120):
            r=score(word,model,content(word))
            for j in range(2):
                p=list(PRIORS)
                for age,n,kind,z in boundaries(word):
                    probs=channels(model,age,n,kind,z)[j]
                    others=channels(model,age,n,kind,1-z)[j]
                    for i in range(3):
                        self.assertAlmostEqual(probs[i]+others[i],1.)
                        p[i]*=probs[i]
                self.assertTrue(isclose(fsum(p),2.**-r["hazard"][j+1],rel_tol=1e-11,abs_tol=1e-300))
        self.assertEqual(draw(model,[],6),draw(model,[],6))

    def test_history(self):
        checked(ROOT/"byte_local_report.json",HISTORY)
        added=checked(ROOT/"hazard_eighth.json",EIGHTH)
        self.assertEqual(tuple(added["history"]),PREVIOUS)
        seen={i for pairs in json.loads((ROOT/"massive_panel.json").read_text())["ids"].values()
              for i,_ in pairs}
        for token,key,pin in zip("vtfghs",("second","third","fourth","fifth","sixth","seventh"),
                                 PREVIOUS,strict=True):
            d=json.loads((ROOT/"reserve_panels.json").read_text())["panels"]["a"]["sample"] if token=="s" \
                else json.loads((ROOT/("massive_"+token+".json")).read_text())[key]
            self.assertEqual(digest(sorted(d["selection"])),pin)
            ids={i for i,_ in d["selection"]}
            self.assertTrue(seen.isdisjoint(ids))
            seen.update(ids)
        ids={i for i,k in added["selection"]}
        self.assertEqual(len(ids),160)
        self.assertTrue(seen.isdisjoint(ids))


if __name__=="__main__":
    unittest.main()
