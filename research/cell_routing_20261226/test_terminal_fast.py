from pathlib import Path
import unittest

from prefix import HERE
from terminal_exhaust import counts
from terminal_gate import S,utilities
from terminal_specialize import variants


class FastTerminal(unittest.TestCase):
    def test_generation(self):
        v = variants()
        self.assertEqual(v["threshold"],(HERE/"terminal_fast.hepta").read_bytes())
        self.assertEqual(v["original"],(HERE/"terminal.hepta").read_bytes())
        self.assertNotIn(b'"word"',v["loads"])
        self.assertNotIn(b"call(",v["threshold"])

    def test_threshold(self):
        for y in range(6*S+1):
            a,b,c = utilities(y-3*S)
            z = min(2*S,max(0,y-2*S))
            cut = S*(S+5*min(S,z))//(2*S+5*z)
            self.assertEqual(cut,S*(b-c)//(a-c))
        self.assertEqual(6*S//7,7021)

    def test_counts(self):
        d = counts(0,6*S+1)
        self.assertEqual(sum(d),1610842116)
        self.assertEqual(d[4],d[8])
        self.assertEqual(d[10],d[11])
        self.assertEqual(d[10],d[4])
