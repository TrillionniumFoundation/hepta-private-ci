"""Independent, read-only tests of the exact arithmetic and archived evidence."""
from copy import deepcopy
import json
import unittest

from verify import OUT, PREFIX, CASES, Q, R, changes, table, vectors, verify


class IntegerTests(unittest.TestCase):
    def test_fractional_effect(self):
        rows=vectors()
        self.assertEqual([r['projected_q24'] for r in rows],[[0,0,1]]*3)
        self.assertEqual([r['state_q61'][1] for r in rows],[266879977,267009589,267106881])
        self.assertEqual([r['tau_us'] for r in rows],[86400000000,86358059693,86326604290])
        for r in rows[:2]:
            # Replacing the exact state by Q24 reconstruction erases clock credit.
            _,delta=changes(r['bias_q24'],[x*R for x in r['projected_q24']])
            self.assertEqual(delta,[r['delta_q24'][0],0])
            self.assertNotEqual(delta,r['delta_q24'])

    def test_sign_and_clock(self):
        for tau in (1,10,30001,86400000000):
            a=table(0,tau,1)
            self.assertGreater(a[1],0)
            self.assertGreaterEqual(a[2],a[1])
            self.assertLessEqual(a[2],Q*R)
            neg=[-x for x in a]
            ep,dp=changes(0,a)
            en,dn=changes(0,neg)
            self.assertEqual(ep[1],-en[1])
            self.assertEqual(dp[1],-dn[1])
            self.assertEqual(changes(0,a,'Shuffled')[1],[-v for v in dp])
            for arm in ('Scalar','NoEligibility'):
                self.assertEqual(changes(0,a,arm)[1],[0,0])


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((OUT/'native.json').read_bytes())

    def test_accept_original(self):
        self.assertEqual(verify(self.data)['expected_trace_rows'],30)

    def test_reject_claim_drift(self):
        for key in ('source','tree','revision','patch','authority','production','deployment',
                    'cleanup','build_command','listed','all_library_tests'):
            with self.subTest(key=key):
                row=deepcopy(self.data)
                row[key]=None
                with self.assertRaises(ValueError):
                    verify(row)

    def test_reject_every_record_drift(self):
        count=0
        for suffix in CASES:
            key=PREFIX+suffix
            for i in range(len(self.data['exact_cases'][key])):
                row=deepcopy(self.data)
                row['exact_cases'][key][i]+=' 0'
                with self.assertRaises(ValueError):
                    verify(row)
                count+=1
        self.assertEqual(count,36)


if __name__=='__main__':
    unittest.main()

