import unittest

from pointer_bounds import ceiling
from pointer_eval import grade, lookup
from retail_pointer import context
from test_pointer_fit import fixture


class Catalog(unittest.TestCase):
    def test_multi_order(self):
        goal = {"a": {"x", "y"}, "b": {"z"}}
        self.assertIsNone(ceiling(goal, ["a", "c"]))
        self.assertEqual(ceiling(goal, ["a", "b"]), 2)
        counts = grade(goal, {"a":{"x"}, "b":{"z"}, "c":{"y"}})
        self.assertEqual(counts["task_complete"], 0)
        self.assertEqual(counts["task_any_each"], 1)
        self.assertEqual(counts["calls"], 3)
        self.assertEqual(counts["off_order_calls"], 1)

    def test_missing(self):
        goal = {"a":{"x"}}
        r = grade(goal, {})
        self.assertEqual(r["trials"], 1)
        self.assertEqual(r["task_any_each"], 0)
        self.assertEqual(r["calls"], 0)

    def test_lookup(self):
        c = context(fixture(), (("pillow",),))
        catalog = {p:dict(product_id=p, variants={"v":1}) for p in c.products}
        self.assertEqual(lookup(catalog, c, c.rule, 1), {"11"})
        with self.assertRaises(ValueError):
            lookup(catalog, c, (1, 1), 2)
        catalog["11"]["product_id"] = "10"
        with self.assertRaises(ValueError):
            lookup(catalog, c, c.rule, 1)


if __name__ == "__main__":
    unittest.main()
