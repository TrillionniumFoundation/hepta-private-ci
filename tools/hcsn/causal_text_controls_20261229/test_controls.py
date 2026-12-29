"""Synthetic-only protocol and normalization tests. No book reads."""
import unittest
import numpy as np
from counts import Interpolated
from protocol import targets,windows
from manual import predict


class Tests(unittest.TestCase):
    def test_boundaries(self):
        book={1:bytes(range(130)),2:bytes(range(65)),3:b"zz"}
        chunks=list(windows(book,[1,2,3]))
        self.assertEqual([len(r)-1 for _,r in chunks],[64,64,64,1,1])
        self.assertEqual(sum(len(r)-1 for _,r in chunks),targets(book,[1,2,3]))
        for i in book:
            self.assertEqual(b"".join(r[1:] for k,r in chunks if k==i),book[i][1:])
        model=Interpolated(row for _,row in chunks)
        self.assertNotIn(bytes([63,64]),model.tables[2])
        self.assertIn(bytes([64]),model.tables[1])
        self.assertNotIn(bytes([129,0]),model.tables[2])

    def test_manual(self):
        for prefix in [bytes([k]) for k in range(256)]+[b"w"*64,b"YOU",b"\xe2\x80",b"a. "]:
            p=predict(prefix)
            self.assertTrue((p>0).all())
            self.assertAlmostEqual(p.sum(),1.)
        for prefix in (b"",b"x"*65):
            with self.assertRaises(ValueError):
                predict(prefix)

    def test_exact_counts(self):
        # Four targets. In suffix 'a' we see b and c once, so backoff mass is 1/2.
        model=Interpolated([b"abaca"])
        p=model.predict_all(b"za")
        expected=(1.+3./256)/7
        self.assertAlmostEqual(p[0][98],expected)
        self.assertAlmostEqual(p[1][98],(1+2*expected)/4)
        np.testing.assert_array_equal(p[1],p[5])
        self.assertAlmostEqual(model.bigram[97,99],1.1/(2+25.6))
        self.assertEqual(model.training_targets,4)

    def test_no_update(self):
        model=Interpolated([b"abacabadaba"])
        before=np.stack(model.predict_all(b"aba"))
        for i in range(256):
            model.predict_all(bytes([i]))
        np.testing.assert_array_equal(before,np.stack(model.predict_all(b"aba")))
        for p in before:
            self.assertTrue(np.isfinite(p).all() and (p>0).all())
            self.assertAlmostEqual(p.sum(),1.)

    def test_escaped_utf8_and_exact_length(self):
        prefixes=[b"\r",b"\xe2",b"\xe2\x80",b"sh",b"w"*64]
        m=Interpolated([b"sh",b"\xe2\x80\x94",b"v"*65])
        for prefix in prefixes:
            self.assertTrue(all(len(p)==256 for p in [predict(prefix),*m.predict_all(prefix)]))


if __name__=="__main__":
    unittest.main()
