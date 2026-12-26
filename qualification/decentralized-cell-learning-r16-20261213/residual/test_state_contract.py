"""State validity and witness immutability regression checks."""
from dataclasses import FrozenInstanceError
import unittest

import numpy as np

from residual_guard import IntegerRidgeState


class StateContract(unittest.TestCase):
    def test_invalid_update_cannot_partially_change_exact_system(self):
        state = IntegerRidgeState(2, 2, 1)
        state.add([0], np.array([[1, 1]], dtype=np.uint8), np.array([1]))
        previous = state.moments()
        version = state.version
        invalid = [
            lambda: state.add([0], np.array([[0, 1]]), np.array([0])),
            lambda: state.add([1, 1], np.ones((2, 2), dtype=int), np.array([0, 0])),
            lambda: state.add([1.5], np.array([[1, 1]]), np.array([0])),
            lambda: state.add([True], np.array([[1, 1]]), np.array([0])),
            lambda: state.add([1], np.array([[2, 1]]), np.array([0])),
            lambda: state.add([1], np.array([[1., 1.]]), np.array([0])),
            lambda: state.add([1], np.array([[1, 1]]), np.array([2])),
            lambda: state.remove([0, 9]),
            lambda: state.remove([0, 0]),
        ]
        for update in invalid:
            with self.assertRaises(ValueError):
                update()
            for before, after in zip(previous, state.moments()):
                np.testing.assert_array_equal(before, after)
            self.assertEqual(state.live_count, 1)
            self.assertEqual(state.version, version)

    def test_snapshot_and_cached_norms_do_not_change_with_public_copies(self):
        state = IntegerRidgeState(2, 2, 1)
        state.add([0], np.array([[1, 1]]), np.array([1]))
        weights = np.array([[0., 1. / 3.], [0., 1. / 3.]])
        query = np.array([[1, 1]])
        witness = state.witness(weights)
        before = witness.decide(query)
        self.assertEqual(before[0].action, 1)
        witness.numerators[:] = 0
        witness.residual[:] = 999
        weights[:] = 999
        with self.assertRaises(FrozenInstanceError):
            witness.ridge = 999
        self.assertEqual(before, witness.decide(query))
        state.remove([0])
        self.assertEqual(before, witness.decide(query))
        self.assertNotEqual(witness.version, state.version)
        self.assertEqual(state.witness(np.zeros((2, 2))).decide(query)[0].action, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
