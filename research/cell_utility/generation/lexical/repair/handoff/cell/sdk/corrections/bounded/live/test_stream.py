from itertools import product
from io import BytesIO
import unittest

from .pipe import MODES, local_program, read_menu, menu
from .stream import Attached, Client, WINDOWS


def exercise(transport):
    client = Client(transport)
    client.begin()
    client.end()
    client.begin()
    for i in range(14):
        guesses, online = client.announce((i, i, i))
        if transport.immediate:
            assert len(online) == 3
        else:
            assert online is None
        client.respond((0, i % 7, 1))
        if i in (4, 8):
            client.flush()
    client.end()
    client.begin()
    client.announce((6,))
    client.respond((0,))
    client.end()
    return client.finish()


class Stream(unittest.TestCase):
    def test_menu(self):
        for n in (1, 2, 3):
            for values in product(range(14), repeat=n):
                for fresh in (True, False):
                    block = BytesIO(menu(values, fresh)+b"\xfe")
                    self.assertEqual(read_menu(block.read(1), block.read), (values, fresh))
                    self.assertEqual(block.read(), b"\xfe")

    def test_confirmation(self):
        client = Client(Attached(8))
        with self.assertRaises(ValueError):
            client.respond([0])
        client.begin()
        for values in ([], [14], [-1], "raw", ["raw"]):
            with self.assertRaises(ValueError):
                client.announce(values)
        client.announce([13])
        for f in (client.flush, client.end, client.begin, client.finish):
            with self.assertRaises(ValueError):
                f()
        for labels in ([7], [1, 6], [False]):
            with self.assertRaises(ValueError):
                client.respond(labels)
        client.respond([6])
        client.flush()
        client.flush()
        client.end()
        status = client.finish()
        self.assertEqual(status["waits"], [1]+[0]*7)
        self.assertEqual(status["partial"], 1)
        with self.assertRaises(ValueError):
            client.finish()

    def test_stale(self):
        client = Client(Attached(2))
        client.begin()
        pred = client.announce([3])
        self.assertEqual(pred, ((1,), (1,)))
        client.respond([5])
        pred = client.announce([3])
        self.assertEqual(pred, ((5,), (1,)))
        client.respond([5])
        client.end()
        result = client.finish()
        self.assertEqual((result["actual_wrong"], result["live_wrong"], result["lost"]), (1, 2, 1))

    def test_actual(self):
        with local_program([str(i) for i in range(13)]) as pipe:
            for width in WINDOWS:
                result = exercise(Attached(width))
                for mode in MODES:
                    other = exercise(pipe.branch(width, mode))
                    for key in ("live_wrong", "actual_wrong", "waits", "lost", "gained", "changed",
                                "partial", "events", "errors", "delivered"):
                        self.assertEqual(other[key], result[key])
                    self.assertEqual(other["bytes"]["menu"], 43)
                    self.assertEqual(other["bytes"].get("preview", 0), 29 if mode == "preview" else 0)
                    if mode != "direct":
                        self.assertEqual(other["bytes"]["payload"], result["bytes"]["payload"])
