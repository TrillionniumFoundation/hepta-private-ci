"""Normal small-array reference, check cold read and next head across rounds."""
from dataclasses import replace
import unittest

import numpy as np

if __package__:
    from . import pen_ridge_artifact as A
else:
    import pen_ridge_artifact as A

M = A.M


class Readout(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(144)
        self.matrix = rng.normal(size=(6,5))
        self.mean = rng.normal(size=6)
        self.scale = np.linspace(0.75,1.25,6)
        self.b = A.Basis.pack("a"*64,self.matrix,self.mean,self.scale)
        self.x = np.column_stack([rng.normal(size=(24,6)),np.ones(24)])
        self.raw = rng.normal(size=(8,5)).astype(np.float32)
        self.prior = np.zeros((7,10))
        self.g1,self.a = self.fit(1,self.prior)
        self.g2,self.d = self.fit(2,self.g1.weights,self.a)

    def inputs(self,g,prior):
        plan = M.freeze(g,[12,12],self.b.recipe,"b"*64,prior,1)
        messages = [M.contribute(plan,j,self.x[12*j:12*(j+1)],(np.arange(12)+j+g)%10)
                    for j in range(2)]
        return plan,messages

    def fit(self,g,prior,prev=None):
        return A.candidate(self.b,*self.inputs(g,prior),prev)

    def test_reference(self):
        state = np.zeros(6)
        for frame in self.raw:
            state = 0.5*state + 0.5*np.tanh(self.matrix @ frame + 0.2*state)
        expected = np.r_[(state-self.mean)/self.scale,1] @ self.g2.weights
        np.testing.assert_allclose(self.d.predict(self.raw), expected, atol=1e-12, rtol=1e-12)

    def test_equal_readers(self):
        first = A.Snapshot.cold(self.a.pin,*self.a.parts)
        old = first.predict(self.raw)
        second = first.next_head(self.d.pin,self.d.weights)
        self.assertIs(second.basis,first.basis)
        self.assertEqual(first.predict(self.raw),old)
        self.assertEqual(self.d,second)
        self.assertNotEqual(self.a.pin.head,self.d.pin.head)
        self.assertEqual(self.d,A.Snapshot.cold(self.d.pin,*self.d.parts))
        self.assertEqual(tuple(map(len,self.d.parts)),(240,96,560))

    def test_missing_value(self):
        plan,parts = self.inputs(2,self.g1.weights)
        outcome,model = A.candidate(self.b,plan,parts[:1],self.a)
        self.assertIsNone(model)
        self.assertFalse(outcome.applied)
        self.assertEqual(outcome.missing,(1,))
        np.testing.assert_array_equal(self.g1.weights,outcome.weights)

    def test_basis_must_be_frozen(self):
        basis = A.Basis.pack(self.b.recipe,self.matrix,self.mean+0.5,self.scale)
        with self.assertRaisesRegex(ValueError,"basis changed"):
            A.candidate(basis,*self.inputs(2,self.g1.weights),self.a)

    def test_adjacent_only(self):
        with self.assertRaisesRegex(ValueError,"adjacent"):
            self.a.next_head(replace(self.d.pin,generation=3),self.d.weights)

    def test_exact_reader(self):
        with self.assertRaisesRegex(ValueError,"immutable byte count"):
            A.Snapshot.cold(self.a.pin,*self.a.parts[:2],self.a.weights[:504])

    def test_input_precision(self):
        self.assertEqual(self.a.predict(self.raw),self.a.predict(self.raw.astype(np.float64)))


if __name__ == "__main__":
    unittest.main()
