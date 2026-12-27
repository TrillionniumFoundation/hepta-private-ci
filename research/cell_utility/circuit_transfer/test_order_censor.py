from collections import Counter
from dataclasses import replace
from pathlib import Path
import json
import os
import unittest
import order_censor as c


def candidate(cue,prefix):
    return (("a","b","c"),1,1) if prefix==("x",) else ((),1,1)


def fake(h,ids):
    return candidate,candidate


def trial(i,owner=0):
    return c.u.Record(i,"g",owner,0,frozenset(),("x","a","b","c"),(0,)*4)


class Selective(unittest.TestCase):
    def test_no_suffix_access(self):
        def tokens():
            yield "x"
            raise RuntimeError("unexpected teacher call")
        history = Counter({((1,3),0):3})
        self.assertEqual(c.action(candidate,0,tokens(),history),(1,("a","b","c")))
        history[((1,3),0)] = 2
        with self.assertRaises(RuntimeError):
            c.action(candidate,0,tokens(),history)

    def test_mutate_hidden_target(self):
        rows = [trial(i) for i in range(4)]
        before,after = [],[]
        good,t = c.play(rows,fake,range(4),"past","stop",before)
        # Change every unobserved property, preserving only the first observed action.
        rows[2] = replace(rows[2],target=("x","z"),previous=(0,0))
        bad,r = c.play(rows,fake,range(4),"past","stop",after)
        self.assertEqual(before,after)
        self.assertEqual(good["all"][6]-bad["all"][6],5)
        self.assertEqual([z[0] for z in t],[0,0,1,1])
        self.assertEqual([z[4] for z in r],[1,1,0,0])
        self.assertEqual(t[-1],r[-1])
        self.assertEqual(before[-1][2],[0,1])
        self.assertEqual(before[-1][3],[0,3,3])

    def test_same_batch(self):
        a,b = [],[]
        rows = [trial(0),trial(1),trial(1,1),trial(2)]
        c.play(rows,fake,range(3),"past","stop",a)
        rows[1] = replace(rows[1],target=("x","z"),previous=(0,0))
        c.play(rows,fake,range(3),"past","stop",b)
        self.assertEqual(a[1][:2],b[1][:2])
        self.assertNotEqual(a[1][3],b[1][3])
        self.assertEqual(c.select("past",[0,1,2]),2)
        self.assertEqual(c.select("past",[0,1,1]),1)
        self.assertEqual(c.select("past",[0,0,0]),0)

    def test_archive_accounting(self):
        obj = json.loads((c.HERE/"order_censor.json").read_bytes())
        base = json.loads((c.HERE/"order_timeline.json").read_bytes())["orders"]
        self.assertEqual(set(obj["orders"]),set(base))
        self.assertEqual(c.summary(obj["orders"]),obj["summary"])
        for label,item in obj["orders"].items():
            for feedback,block in item.items():
                for name,arm in block.items():
                    n,size,takes,hits,errors,replaced,value,last = arm["all"]
                    self.assertEqual([n,size],[756,5201])
                    self.assertEqual(takes,hits+errors)
                    self.assertEqual(value,replaced-2*errors)
                    self.assertEqual(value,sum(arm["domains"].values()))
                    self.assertEqual(arm["available"],n-(takes if feedback=="stop" else 0))
                    self.assertEqual(arm["all"],list(map(sum,zip(*(arm[k] for k in c.KINDS),strict=True))))
                    if name=="past":
                        for domain,trace in arm["decisions"].items():
                            self.assertEqual(len(trace),4)
                            self.assertEqual(sum(v[6] for v in trace),arm["domains"][domain])
                            for pick,l,s,b,k,t,z in trace:
                                self.assertEqual(pick,c.select("past",[0,l,s]))
                                self.assertEqual(k,b-(t if feedback=="stop" else 0))
                    elif feedback=="shadow":
                        for key in ("all",*c.KINDS):
                            self.assertEqual(arm[key],base[label][name][key])

    @unittest.skipUnless(os.getenv("ORDER_ARCHIVE") and os.getenv("ORDER_TELE"),"raw public simulation archives")
    def test_rebuild(self):
        result = c.report(*[Path(os.environ[k]) for k in ("ORDER_ARCHIVE","ORDER_TELE")])
        self.assertEqual(result,json.loads((c.HERE/"order_censor.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
