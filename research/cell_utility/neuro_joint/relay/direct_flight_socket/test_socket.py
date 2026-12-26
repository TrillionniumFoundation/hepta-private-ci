import socket
import unittest

from ..direct_flight_stream.state import encode as bitmap, transition
from .interruption import fixtures
from .protocol import (Link, confirm, decode, decode_short, diff, encode, encode_short,
                       install, sparse)


class SocketTests(unittest.TestCase):
    def test_zero_late_and_shortened(self):
        with self.assertRaises(ValueError):
            encode_short(577, {})
        with self.assertRaises(ValueError):
            decode_short(1, True, encode_short(2, {}))
        for values in ({}, {1: 8, 2: 4, 127: 15}):
            data = encode_short(576, values)
            self.assertEqual(decode_short(576, True, data), values)
            with self.assertRaises(ValueError):
                decode_short(576, True, data[:-1])
        a, b = socket.socketpair()
        with a, b:
            a.sendall(encode_short(1, {0: 8})[:-1])
            a.shutdown(socket.SHUT_WR)
            with self.assertRaises(EOFError):
                Link(b, 0, 1, {}).consume(3, None, 1)

    def test_install(self):
        old = bitmap({0: 7, 23: 3, 127: 1})
        new = bitmap({23: 3, 127: 4})
        self.assertEqual(diff(old, old), {})
        self.assertEqual(diff(old, new), {0: 0, 127: 4})
        self.assertEqual(install(old, diff(old, new)), new)
        for n in (23, 24, 25):
            table = bitmap({i: 1 for i in range(n)})
            self.assertEqual(type(diff(bytes(48), table)) is bytes, n >= 24)

    def test_control_and_full(self):
        for kind, data in ((5, None), (1, bytes(48)), (2, bytes(48)), (3, {}), (4, bytes(48)), (6, None)):
            msg = encode(kind, 1, 0, bytes(32), 0, data)
            value, ack = decode(kind, 1, 0, bytes(32), 0, msg)
            self.assertEqual(value, data)
            confirm(kind, 1, 0, 0, msg, ack)

    def test_day_merge(self):
        seen = {}
        table = bitmap({0: 3})
        original, replay = table, table
        before, current = {}, {}
        for facts in ({0: 1}, {0: 1}, {0: 4}, {0: 13}, {0: 1}, {1: 8}):
            seen, body = sparse(seen, facts)
            original, before, a, b = transition(original, before, [facts])
            replay, current, c, d = transition(replay, current, [body])
            self.assertEqual((original, before, a, b), (replay, current, c, d))
        with self.assertRaises(ValueError):
            sparse(seen, {0: 2})

    def test_missing_receipts(self):
        out = fixtures()
        self.assertEqual(out["complete"]["confirmed"], 1)
        for name in ("missing", "wrong"):
            self.assertEqual(out[name]["attempted"], 1)
            self.assertEqual(out[name]["applied"], 1)
            self.assertEqual(out[name]["confirmed"], 0)
