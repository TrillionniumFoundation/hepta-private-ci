from hashlib import sha256
import unittest
from .stream import GROUP,LOC,REPS,read,programs
from .evidence import RULES,TASKS


class Locked(unittest.TestCase):
    def test_immutable(self):
        for name,answer in (("history","d0f0b18628aac0b88b2deb72d4c9d6caeb57d38d2721b8ffc72f71bb4cf5973b"),
                            ("future","001ba620c752ffd30db4af4d324d96fd5ad276fa1d1b052926b245629c45d3da")):
            self.assertEqual(sha256((LOC/(name+".json")).read_bytes()).hexdigest(),answer)
            self.assertEqual(read(LOC,name+".json")["seed"]+"\n",(LOC/(name+".txt")).read_text())
        self.assertEqual(programs(),read(LOC,"history.json")["pins"])

    def test_fail_both_gates(self):
        h=read(LOC,"history.json")
        f=read(LOC,"future.json")
        self.assertFalse(f["passes"])
        for group,target in zip(GROUP,(1,51),strict=True):
            self.assertEqual(h[group]["counts"]["submitted"],REPS*TASKS)
            for rule in RULES:
                times=h[group]["positions"][rule]
                self.assertEqual(len(times),REPS)
                self.assertTrue(all(0<=t<=TASKS for t in times))
                self.assertEqual(sum(t>0 for t in times),target if rule=="pooled" else 0)
            for law in GROUP:
                change=f[group][law]["rules"]["pooled"]["delta"]
                self.assertEqual(change["completion"],0)
                self.assertEqual(change["calls"],0)
                self.assertEqual(change["J"]>0,law=="alternative")
                self.assertEqual(change["pooled_CVaR95"]<0,law=="alternative")
