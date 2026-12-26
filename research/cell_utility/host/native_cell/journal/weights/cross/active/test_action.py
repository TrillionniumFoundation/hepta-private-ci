"""Small examples. The full certificate is recalculated by action.py."""
import unittest

from .action import Action, Price, independent_limit


class Small(unittest.TestCase):
    def test_leaf_and_orbit(self):
        engine = Action(6)
        # Adjacent 'one' and 'parity' states share the same active set and base.
        subset = 2 | 4
        self.assertEqual(engine.loss(subset), 7)
        self.assertEqual(engine.direct_loss(subset), 7)
        self.assertEqual(engine.cost(engine.canonical(subset), 1, False), Price(0, 3, 2))
        self.assertEqual(engine.cost(engine.canonical(subset), 1, True), Price(0, 3, 2))
        self.assertEqual(engine.next_question(subset, 1, True), 63)

    def test_capacity(self):
        self.assertEqual(independent_limit(6, 6, 1)[0], False)
        self.assertEqual(independent_limit(5, 7, -1), (False, 0))


if __name__ == "__main__":
    unittest.main()
