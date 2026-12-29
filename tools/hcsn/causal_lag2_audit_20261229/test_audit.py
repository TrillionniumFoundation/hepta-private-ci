"""Synthetic negative cases and archived-panel checks. No source books needed."""
import unittest
import numpy as np

from audit import paired,read,compare,development
from replay import predict,prefix
from sample import nameforms,overlap


class Tests(unittest.TestCase):
    def test_gate_and_ties(self):
        self.assertFalse(paired([0]*21,[1]*15+[0]*6)['passed'])
        self.assertTrue(paired([0]*21,[1]*16+[0]*5)['passed'])
        self.assertFalse(paired([0]*21,[.0001]*21)['passed'])
        self.assertFalse(paired([0]*21,[1]+[.1]*15+[-.4]*5)['passed'])
        self.assertEqual(paired([0]*21,[0]*21)['p'],1.)
        self.assertEqual(paired([0]*21,[1]*16+[0]*5)['p'],2**-15)

    def test_duplicate_and_alias(self):
        self.assertTrue(nameforms('Brontë, Anne') & nameforms('Anne Bronte'))
        self.assertTrue(nameforms('Dunsany, Lord') & nameforms('Lord Dunsany'))
        now=[bytes(385)]*2
        report=overlap(now,[bytes(385)])
        self.assertEqual(report['window']['repeated_after_first'],1)
        self.assertEqual(report['all_64_target_segments']['present_in_previous'],8)

    def test_causal_changes(self):
        table=[[1/256]*256 for _ in range(256)]
        left=prefix(bytes(64))
        right=prefix(bytes([1])*64)
        y=predict({},[table,table],bytes(385),left,right)
        changed=predict({},[table,table],bytes(64+257)+bytes([1])*64,left,right)
        self.assertTrue(np.array_equal(y[:256],changed[:256]))
        self.assertFalse(np.array_equal(y[256],changed[256]))
        alternate=predict({},[table,table],bytes(385),left,left)
        self.assertTrue(np.array_equal(alternate[:,0],alternate[:,1]))
        self.assertTrue(np.array_equal(np.delete(y,1,1),np.delete(alternate,1,1)))
        self.assertTrue(np.array_equal(y[:,0],y[:,7]))

    def test_summary_rejection(self):
        self.assertEqual(development()['curves']['best'],['2-0-correct'])
        for group in ('slots','authors'):
            a,r=read(group)
            self.assertLess(compare(a,r)[0],1e-12)
            r['arms']['0.1B']['256']['wrong']['wins']+=1
            with self.assertRaises(ValueError):
                compare(a,r)


if __name__=='__main__':
    unittest.main()
