from unittest import TestCase

from . import second as s, check_second as c


class Terminal(TestCase):
    def test_revelation_index(self):
        main = s.b.representative(s.b.KNOWN)
        independent = c.audit.reduce(c.review.FULL)
        self.assertEqual(main,independent)
        self.assertIn(main,s.b.tree()[-1])
        self.assertIn(independent,c.review.states()[-1])
        self.assertEqual(s.b.price(main,s.menu.RATE),s.b.price(s.b.KNOWN,s.menu.RATE))
