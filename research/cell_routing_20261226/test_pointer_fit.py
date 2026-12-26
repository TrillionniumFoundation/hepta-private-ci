import json
import unittest
import numpy as np

from pointer_fit import design, estimate, moments
from retail_pointer import context, contexts, split


def fixture():
    return dict(order_id="o", items=[
        dict(name=n, item_id=str(i), product_id=str(i+10), price=i+1, options={"size":"xl"})
        for i, n in enumerate(("lamp", "pillow", "book"))])


class Features(unittest.TestCase):
    def test_no_future(self):
        row = fixture()
        prefix = [dict(role="user", content="I want the book"),
                  dict(role="assistant", tool_calls=[
                      dict(name="get_order_details", arguments={"order_id":"o"})]),
                  dict(role="tool", requestor="assistant", content=json.dumps(row))]
        a, = contexts(dict(messages=prefix), {"o": row})
        b, = contexts(dict(messages=prefix+[dict(role="user", content="actually lamp")]), {"o": row})
        self.assertTrue(np.array_equal(a.x, b.x))
        self.assertEqual(a.rule[0], 2)
        self.assertEqual(a.x.shape, (3, 65))
        self.assertEqual(list(contexts(dict(messages=prefix[2:]), {"o": row})), [])

    def test_pairs_and_merging(self):
        x = context(fixture(), (("lamp",),)).x
        p = (0, x, np.array([1, 0, 0]))
        q = (2, x, np.array([0, 1, 1]))
        z, _ = design([p, q], True)
        self.assertEqual(z.shape, (4, 65))
        self.assertTrue(np.array_equal(z[:2], -z[2:]))
        merged = moments(*design([p], True)) + moments(*design([q], True))
        self.assertTrue(np.array_equal(merged, moments(*design([p, q], True))))
        self.assertTrue(np.all(estimate(merged) == 0))

    def test_owner_folds(self):
        all_owners = {x:str(x % 36) for x in range(100)}
        visited = []
        for k in range(6):
            a, b = split(all_owners, k)
            self.assertEqual(len(set(a) & set(b)), 0)
            visited.extend(b)
        self.assertEqual(sorted(visited), sorted(set(all_owners.values())))


if __name__ == "__main__":
    unittest.main()
