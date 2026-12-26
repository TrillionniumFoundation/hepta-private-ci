import json
import os
import unittest
from fractions import Fraction as F
from pathlib import Path

import numpy as np

import window_worker as w
import window_live as live


def stable(r):
    return dict(r,packets=[{k:v for k,v in rec.items() if k not in ("cpu_ns","received")}
                           for rec in r["packets"]])


class WindowExecution(unittest.TestCase):
    def test_columns(self):
        counts = np.array([[w.width(i,t) for t in range(225)] for i in range(15)])
        self.assertTrue(np.all(counts.sum(1)==8192))
        self.assertEqual(counts[:,0].tolist(),[16]*15)
        self.assertEqual(int((counts.sum(0)-counts.min(0)).max()),512)
        for index,(kind,p) in enumerate(w.CASES):
            options = set(w.probs(index*64))
            if kind=="fair":
                self.assertEqual(options,{p})
            else:
                self.assertEqual(len(options),1 if kind=="shared" else 2)
                self.assertTrue(options<={p-F(1,250),p+F(1,250)})

    def test_replay(self):
        choice = [0,64,256,320,512]
        init = np.zeros((w.LENGTH,w.M),int)
        for phase in (0,1):
            a = np.zeros((3,w.LENGTH,w.M),int)
            for trial in choice:
                rates = [w.rate_words(p) for p in w.probs(trial)]
                for i in range(w.M):
                    a[:,trial,i] = w.episode(trial,i,phase,int(init[trial,i]),rates)[2:]
            live.check_replay(phase,choice,init,a)
            if phase==0:
                init = a[0].copy()
            a[1,0,0] += 1
            with self.assertRaises(ValueError):
                live.check_replay(phase,choice,init,a)

    def test_bad_request(self):
        for args in [(0,0,[],b""),(4,1,[],b""),(0,1,[0],b""),
                     (0,1,[0,0],b""),(1,1,[1000],b"")]:
            role,phase,rounds,initial = args
            with self.assertRaises(ValueError):
                w.execute(dict(role=role,phase=phase,rounds=rounds,initial=initial))

    def test_account(self):
        result = json.loads((live.HERE/"window_receipt.json").read_text())
        self.assertEqual(result["observations"],576*240+512*8176*15)
        self.assertEqual(result["logical"],24000)
        self.assertEqual(len(result["packets"]),8)
        self.assertEqual([x["advance"] for x in result["cases"]],[64]*8+[0])
        for rec,(scope,rate) in zip(result["cases"],w.CASES):
            self.assertEqual([scope,str(rate)],[rec["scope"],rec["truth"]])
            self.assertLessEqual(abs(rec["normalized"]-rec["successful"]),
                                 min(rec["flipped"],rec["received"]))
            self.assertEqual(sum(rec["full"]),64)
            self.assertEqual(F(rec["training"]["conditional_support"]),
                F(rec["training"]["slope"])*(F(rec["successful"],rec["received"])-w.Q)*
                F(rec["training"]["expected_arrivals"]))
        self.assertEqual(result["cases"][-1]["training"]["negative_members"],960)

    @unittest.skipUnless(os.getenv("WINDOW56"),"requires separate CPU replay")
    def test_other_implementation_paths(self):
        replay = json.loads((Path(os.environ["WINDOW56"])/"check.json").read_bytes())
        actual = json.loads((live.HERE/"window_receipt.json").read_bytes())
        self.assertEqual(stable(replay),stable(actual))


if __name__=="__main__":
    unittest.main()
