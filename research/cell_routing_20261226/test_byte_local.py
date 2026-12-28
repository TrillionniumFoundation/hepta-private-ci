import json
from math import fsum
from pathlib import Path
import unittest

from byte_cell import STOP,events,train
from byte_local import Local,START,WIDTHS,sample,score,update
from byte_local_trial import DIFFICULT,SIZES,gates
from byte_mix import FIRST,Head,allowed


class RequestFrequency(unittest.TestCase):
    def test_mass_at_start_and_incomplete_characters(self):
        legal_sets=set()
        self.assertEqual(tuple(sum(Local.category(y)==k for y in FIRST if y!=STOP)
                               for k in range(4)),WIDTHS)
        for text in ("","test THIS","éèë","ࠀ中界","\ud7ff","한글","مرحبا","𐀀🙂\U0010ffff"):
            a=Local()
            for keys,y in events(text):
                legal=allowed(keys[-1])
                legal_sets.add(legal)
                before=(list(a.types),dict(a.leads),a.size)
                mass=fsum(a.predict(legal,b) for b in legal)
                self.assertAlmostEqual(mass,1.,places=13)
                self.assertEqual(before,(a.types,dict(a.leads),a.size))
                a.learn(legal,y)
        self.assertEqual(len(legal_sets),6)
        with self.assertRaises(ValueError):
            Local().predict(allowed(b"\xe0"),STOP)

    def test_suffix_cannot_change_prediction(self):
        def run(text):
            stream=[]
            a=Local()
            weights=START
            head=Head(train(["coffee","test"]))
            for keys,y in events(text):
                legal=allowed(keys[-1])
                states={b:update(weights,(*head.values(keys,legal,b)[-3:],a.predict(legal,b)))
                        for b in sorted(legal)}
                stream.append(states)
                self.assertAlmostEqual(fsum(p for p,next_w in states.values()),1.,places=12)
                weights=states[y][1]
                a.learn(legal,y)
            return stream
        for before in ("","你好","hé! ","世界 café","💡","xxxxxx"*5):
            a=run(before+"a")
            b=run(before+"东")
            n=len(before.encode("utf-8"))+1
            self.assertEqual(a[:n],b[:n])

    def test_no_other_request_or_training_in_A(self):
        warm=Head(train(["hello","orange"]))
        cold=Head({})
        for text in ("","hello","世界","éèë","𐀀🙂"):
            before=score(text,warm)
            after=score(text,cold)
            self.assertEqual(before["bits"]["a"],after["bits"]["a"])
            for r in (before,after):
                self.assertLessEqual(r["bits"]["p"],r["bits"]["a"]+3+1e-8)
                self.assertLessEqual(r["bits"]["p"],r["bits"]["m"]+1+1e-8)
                self.assertLessEqual(r["gap"],1e-8)
            score("abcdefgh",warm)
            self.assertEqual(score(text,warm),before)
        self.assertEqual(sample(warm,[],8,12),sample(warm,[],8,12))

    def test_a_mixed_gain_is_not_a_transfer_finding(self):
        data=json.loads((Path(__file__).resolve().parent/"byte_local_report.json").read_bytes())
        self.assertEqual(data["strings"],(2320+2900)*len(SIZES)+2320)
        for k,v in data["by_size"].items():
            full=v["178"]
            self.assertEqual(gates(full,v),data["panels"][k])
            for lang in DIFFICULT[:3]:
                self.assertEqual(full["all"]["wins"][lang]["a"][:2],[0,0])
            self.assertTrue(data["panels"][k]["all"]["quality"])
            self.assertFalse(data["panels"][k]["all"]["moves"])
        self.assertEqual(data["decision"],dict(quality=True,draws=True,curve=True,moves=False))


if __name__=="__main__":
    unittest.main()
