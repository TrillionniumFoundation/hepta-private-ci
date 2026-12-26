import json
from unittest import TestCase
from . import replay as q


class Widths(TestCase):
    def test_exact(self):
        policy=json.loads((q.HERE/"selection.json").read_bytes())
        opts=q.settings(policy)
        self.assertEqual(opts["expected"],opts["exact"])
        self.assertEqual(opts["binned"][3:],opts["exact"][3:])
        self.assertEqual(opts["exact"][1:3],(471).to_bytes(2,"little"))
        self.assertEqual(opts["initial-exact"][1:],opts["exact"][1:-24])
        with self.assertRaises(ValueError):
            q.settings(dict(policy,uncertain=["bad"]))
