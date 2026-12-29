"""Offline positive examples at both ends of every synthetic chapter."""
import runpy
from pathlib import Path
import unittest

m=runpy.run_path(str(Path(__file__).with_name("verify438.py")))
N=m['LENGTHS'][:8]

class AddressChecks(unittest.TestCase):
    def test_edges(self):
        positions=[]
        start=0
        for n in N:
            positions.extend((start,start+n-65))
            start+=n-64
        row,tab=m['support'](positions)
        self.assertEqual(row["seen"],16*64)
        for a,n in zip(tab,N):
            self.assertEqual(a,bytes([1])*64+bytes(n-129)+bytes([1])*64)
    def test_repeat_and_overlap(self):
        row,tab=m["support"]([0,0,1])
        self.assertEqual(row["visit_histogram"],[104061-65,1,1,63])
        self.assertEqual(tab[0][:66],bytes([2])+bytes([3])*63+bytes([1,0]))
    def test_last_lag(self):
        p=[832,832-48,832+1]
        _,tab=m["support"](p)
        last=m["expected_probes"](p,tab)["individual_targets"][-1]
        self.assertEqual((last["visits"],last["windows_covering_whole_suffix"]),(47,2))
    def test_passive_observer(self):
        cls=runpy.run_path(str(Path(__file__).with_name("trace438.py")))["ObservedStarts"]
        class R:
            calls=0
            def integers(self,n,*,size):
                i=self.calls
                self.calls+=1
                self.out=x[i*size:(i+1)*size]
                return self.out
        x=m["schedule"](2911,100)
        raw=R()
        obs=cls(raw,2911,100)
        for _ in range(100):
            self.assertIs(obs.integers(103557,size=8),raw.out)
        self.assertTrue(obs.finish()["same_sequence_as_reference"])
        self.assertEqual(raw.calls,100)
    def test_pcg64_vectors(self):
        self.assertEqual(m['schedule'](2911,1),[92420,73830,21111,67774,50311,26145,16440,37744])
        self.assertEqual(m['schedule'](2931,1),[88058,37812,85106,64169,78036,60159,88472,92608])

if __name__=='__main__':
    unittest.main()
