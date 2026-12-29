"""Published numbers from polynomial_tests.rs and edge cases from compact_tests.rs."""
import unittest

import numpy as np

if __package__:
    from .profiles import (CONTEXTS, POINTS, Link, compact_a, current, decode, drive,
                          encode, grid, inside, polynomial_a, polynomial_weights, support)
else:
    from profiles import (CONTEXTS, POINTS, Link, compact_a, current, decode, drive,
                          encode, grid, inside, polynomial_a, polynomial_weights, support)


CASES = np.frombuffer(bytes.fromhex("""
    3fe6501dd19e24f4 bf79641dfaf045ba bf70ed6951f58212 3f79641dfaf043dd 3f60ed6951f58504
    bf60ed6951f58357 3fe62e42fefa39ef 3fd9f323ecbf984c 3fcc8ff7c79a9a22 3fedc97a878d99bc
    3fedd8fc25868353 3fedd31b3dc289d3 3feddc6d81dc08eb 3feddde4d18a5006 3feddeeab6c69ee5
    3fedd1cd7d0d1b17 3fedde211d5e13b6 3feddf7f6032c0d6 3fede734bf8cfa36 3feddfca6df6edae
    3fe6501dd19e24f4 bf9131b892fad213 3f2035f425c27cfc 3f5fad9d31676880 3f814c448a252e81
    bf610d23a2951704 3fe62e42fefa39ef 3fd9f323ecbf984c 3fcc8ff7c79a9a22 3fedc97a878d99bc
    3fedd0cafe9d0a7e 3feddb4c64ac02a8 3fedd43c5af29016 3fede615f873c8db 3feddeeab6c69ee5
    3fede228f1692093 3fedd5e9e3fe64b6 3fedd72814ab81f4 3fee14477e1a74f0 3fedfece8bf55501
    3fe634fac8b7a04e bf7bcdb07de2828f 3f5c3c4aba7160ea bf6f4a0041c418d2 3f7180514a168eea
    3f39e4921f7d6ae0 3fe62e42fefa39ef 3fd9f323ecbf984c 3fcc8ff7c79a9a22 3fedc2ecced2d2ab
    3fedd5b549291fcb 3fedd805884e9f1f 3fedd5dfc92141db 3fede615f873c8db 3feddeeab6c69ee5
    3fede1f2594c9535 3fedd4480bbccb41 3fedd72814ab81f4 3fee01d985025ed0 3fedf74c91a3a494
"""),'>f8').astype(float).reshape(3,20)


def references():
    w = CASES[:,:9]
    actual = grid(decode(encode(w),len(w)),False)
    r = np.abs(actual-CASES[:,9:])
    s,t = (r[:,:6]**2).sum(axis=1), r[:,6:].max(axis=1)
    if not ((s<=1.e-26).all() and (t<=1.e-13).all()):
        raise ArithmeticError('native polynomial references')
    return dict(six_sse=s.tolist(), heldout_maximum=t.tolist())


class Tests(unittest.TestCase):
    def test_reference(self):
        references()

    def test_edges(self):
        a = np.nextafter(1.,0.)
        b = 2.**-26
        self.assertFalse(inside(a,b))
        self.assertTrue(inside(a,np.nextafter(b,0.)))
        self.assertTrue(inside(a,np.nextafter(0.,1.)))
        self.assertTrue(inside(.5,.5))
        d = np.sqrt(.5)
        self.assertFalse(inside(d,d))
        self.assertTrue(inside(np.nextafter(d,0.),np.nextafter(d,0.)))
        with self.assertRaises(ValueError):
            support(np.array([[np.nan,0.]]))

    def test_compact(self):
        tiny, huge = np.nextafter(0.,1.), np.finfo(float).max
        pts = np.vstack((CONTEXTS, [[.25,0.], [.25,.25], [1.25,0.], [huge,-huge], [1.125,0.]]))
        w = np.tile([1.,tiny,.25,-.5,.75,-0.,.5,0.,0.], (len(pts),1))
        r = support(pts)
        a = compact_a(w,r)
        self.assertEqual(a[:5].tobytes(), w[0,1:6].tobytes())
        self.assertTrue((a[5:-1] == 1.).all())
        self.assertEqual(a[-1], 175./256.)
        expected = grid(w[:1],True)[0]
        np.testing.assert_array_equal(current(w,pts,r)[:11],expected)
        w[:,0] = -0.
        self.assertTrue(np.signbit(compact_a(w,r)[5:-1]).all())
        with np.errstate(over='ignore'),self.assertRaises(ValueError):
            w[:,7] = 2.
            current(w,pts,r)

    def test_interpolation(self):
        w = np.arange(27,dtype=float).reshape(3,9)/100.
        a = np.column_stack([polynomial_a(w,x,y) for x,y in CONTEXTS[:6]])
        solved,n = polynomial_weights(a)
        self.assertEqual(n,0)
        np.testing.assert_allclose(solved[:,:6],w[:,:6],rtol=0.,atol=1.e-15)
        np.testing.assert_array_equal(CONTEXTS[:5],POINTS)

    def test_format(self):
        for value in [np.nan, np.inf, -4.]:
            with self.assertRaises(ValueError):
                encode(np.full((1,9),value))
        for size in [0,71,73,240]:
            with self.assertRaises(ValueError):
                decode(bytes(size),1)

    def test_table(self):
        obj = Link(quadratic=True)
        raw = obj.encode()
        self.assertEqual(obj.info,Link.decode(raw).info)
        for broken in [raw[1:],bytes(len(raw)),raw[::-1]]:
            with self.assertRaises(ValueError):
                Link.decode(broken)

    def test_link(self):
        link = Link()
        z = np.linspace(-.2,1.2,65537)
        y = link(drive(.25,z))
        np.testing.assert_allclose(y,np.clip(z,0.,1.),rtol=0.,atol=1.e-7)


if __name__ == '__main__':
    unittest.main()
