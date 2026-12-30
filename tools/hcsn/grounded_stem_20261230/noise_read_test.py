"""Synthetic logic checks, no additional waveform transforms or playback."""
from pathlib import Path
import sys
import unittest
import numpy as np
if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import noise_read as reader
import noise_read_eval as ev


class Contracts(unittest.TestCase):
    def test_invalid(self):
        for fake in (b"",b"x",None,bytes(2048)):
            self.assertEqual(reader.symbol(fake),"?")

    def test_opposition(self):
        self.assertEqual(reader._merge("4",True),"?")
        self.assertEqual(reader._merge("4",False),"4")
        self.assertEqual(reader._merge("1",False),"?")
        self.assertEqual(reader._merge("?",True),"1")

    def test_all_five_slots(self):
        for digit in range(10):
            code=ev.encode(str(digit)*21)
            self.assertEqual(len(code),110)
            self.assertEqual(ev.decode(code),str(digit)*21)
            self.assertFalse(any(s not in "14" for s in code))
            for i,x in enumerate(code):
                for symbol in ("?","4" if x=="1" else "1"):
                    self.assertIsNone(ev.decode(code[:i]+symbol+code[i+1:]))

    def test_boundaries(self):
        low=np.full(5,.97)
        mid=np.array([.1,.42,.43,.2,.1])
        high=np.full(5,.04)
        volume=np.array([.3,.8,.95,.60,.42])
        y=(low,mid,high,.08,volume)
        self.assertTrue(reader._physical(y)[-1])
        high[0]=.08
        self.assertFalse(reader._physical(y)[-1])
        high[0]=.04
        low[-1]=.90
        self.assertFalse(reader._physical(y)[-1])
        low[-1]=.97
        self.assertFalse(reader._physical((low,mid,high,.16,volume))[-1])

    def test_repeat(self):
        expected="1234567890"*2+"0"
        symbols="?"*1+"1"+"?"*2+"4"+"?"*21
        y=ev.assess(symbols,10)
        self.assertEqual((y["hits"],y["aliases"],y["packets_correct"]),(2,0,10))
        self.assertEqual(ev.decode("".join(symbols[int(s)] for s in ev.encode(expected))),expected)


if __name__=="__main__":
    unittest.main()
