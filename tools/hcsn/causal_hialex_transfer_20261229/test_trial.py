"""Metadata-only or synthetic tests; no candidate text or outcome needed."""
import unittest
from trial import *


class Tests(unittest.TestCase):
    def test_selection(self):
        source=select()
        self.assertEqual(source,load(HERE/'SOURCES.json'))
        identities=set()
        for g,group in source['groups'].items():
            self.assertEqual(len(group['files']),EXPECTED[g])
            for row in group['files']:
                self.assertNotIn(row['blob'],identities)
                identities.add(row['blob'])
                self.assertEqual(len(row['positions']),WINDOWS)
                self.assertGreaterEqual(min(np.diff(sorted(row['positions']))),WIDTH)
                self.assertLessEqual(max(row['positions'])+WIDTH,row['bytes'])

    def test_screening(self):
        self.assertEqual(signature(b'x1  y')[1],signature(b'x77\ty')[1])
        a=[signature(bytes([j])) for j in range(80,96)]
        b=a.copy()
        a[0]=signature(b'w0')
        b[0]=signature(b'w1')
        keep,meta=screening('synthetic',[a,b],[[a[1]]],[a[2]])
        self.assertEqual(meta['counts']['normalized']['previous_in_repo'],16)
        self.assertEqual(keep.sum(),14)
        self.assertFalse(keep[1].any())

    def test_gate(self):
        x=np.ones((14,16,5,8))
        keep=np.ones((14,16),bool)
        x[:10,:,:,3:5]+=.25
        self.assertFalse(metrics('HeptaBao',x,keep)['primary'])
        x[10,:,:,3:5]+=.25
        self.assertTrue(metrics('HeptaBao',x,keep)['primary'])
        self.assertFalse(metrics('HeptaBao',x,keep)['beats_direct'])
        keep[0,:9]=False
        self.assertFalse(metrics('HeptaBao',x,keep)['robust_available'])
        with self.assertRaises(ValueError):metrics('HeptaBao',x[:-1],keep[:-1])
        with self.assertRaises(ValueError):metrics('HeptaBao',x[:,1:],keep[:,1:])

    def test_extreme_book(self):
        x=np.ones((14,5,8))
        x[:11,:,3:5]+=.002
        x[0,:,3:5]+=2
        x[-1,:,3:5]-=.2
        self.assertFalse(decision(compare(x)))


if __name__=='__main__':
    unittest.main()
