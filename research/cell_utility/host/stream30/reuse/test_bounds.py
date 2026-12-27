"""Synthetic order and scope witnesses. No public data."""
from collections import Counter
from unittest import TestCase

from ..connection.public import DIRECT, CONNECTION
from .bounds import bounds
from .projection import stages


def search(*names):
    calls = [dict(name=m, id=str(i), arguments=dict(origin="QZZ", destination="ZZQ", date="2024-05-12"))
             for i, m in enumerate(names)]
    return [dict(role="assistant", tool_calls=calls),
            *(dict(role="tool", error=False, id=c["id"]) for c in reversed(calls))]


class Bounds(TestCase):
    def test_scope(self):
        batch = search(DIRECT, DIRECT, CONNECTION)
        stream = batch+search(DIRECT)+[dict(role="user")]+search(DIRECT)
        data = stages(stream, Counter())
        totals = bounds([data], lambda k: k[0] == DIRECT)
        self.assertEqual([totals[x] for x in ("n", "b", "u", "same", "prior", "blocked")], [5, 4, 3, 1, 1, 1])
        self.assertEqual((totals["lru1"], totals["lru4"], totals["u_empty"]), (0, 1, 2))

    def test_break(self):
        malformed = search(DIRECT)
        malformed[-1]["error"] = True
        for boundary in (malformed, search(DIRECT, "get_flight_status"),
                         search("calculate"), [dict(role="assistant")]):
            data = stages(search(DIRECT)+boundary+search(DIRECT), Counter())
            self.assertEqual(len(data), 2)
        self.assertEqual(len(stages(search(DIRECT)+search("book_reservation")+search(DIRECT),
                                    Counter())[0]), 1)

    def test_lru_order(self):
        a, b, c, d, e = (("x", item) for item in range(5))
        result = bounds([[[(a, b, c, d, e), (a, b, e), (b, b)]]], lambda k: False)
        self.assertEqual([result[k] for k in ("same", "prior", "lru1", "lru4")], [1, 4, 1, 3])
