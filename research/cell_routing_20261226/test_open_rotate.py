"""The letter code and its inverse must round-trip both the prompt and the score vector."""
import unittest
import numpy as np

from open_position_check import full
from open_rotate import codes,prompt,same,scores
from open_tasks import LETTERS,examples,render


class Letters(unittest.TestCase):
    def test_identity(self):
        for key in ("s","q"):
            for _,text,_ in examples():
                for h in ("","A","ABCD","CACA"):
                    self.assertEqual(render(key,text,h),prompt(key,text,h,0,True))

    def test_permutation(self):
        for j in range(5):
            for p in (True,False):
                h = "DDAC"
                text = prompt("q","example",h,j,p)
                ring = codes(j)
                self.assertIn("Completed letters: "+", ".join(ring[LETTERS.index(v)] for v in h),text)
                self.assertIn("choose "+(ring[-1] if p else "the finish option")+".",text)
                self.assertEqual([v[0] for v in text.splitlines() if " = " in v],list(ring))
                for i in range(5):
                    raw = np.array([float(v==ring[i]) for v in LETTERS])
                    self.assertEqual(int(np.argmax(scores(raw,j))),i)
                    ban = scores(raw,j,True)
                    self.assertLess(ban[-1],min(ban[:4]))
                    if i<4:
                        self.assertEqual(int(np.argmax(ban)),i)

    def test_consistency(self):
        early = [[4]*64+[(-j)%5]*78 for j in range(5)]
        self.assertEqual(same(early),dict(semantic=[64,0],printed=[0,78]))
        with self.assertRaises(ValueError):
            codes(5)

    def test_full_vocabulary(self):
        class Weights:
            output = np.zeros((2052,3))
            output[:3] = np.eye(3)
            output[2049,0] = 2
            ids = [0,1,3,4,2]
            letters = output[ids]
            unpack = staticmethod(lambda x:x)
        r = full(Weights(),np.eye(3))
        self.assertEqual((r["in_menu"],r["full_finish"],r["menu_finish"]),(2,1,1))
        self.assertEqual(r["by_letter"],[0,1,0,0,1])
        self.assertEqual(r["loss"][-1],1.0)
