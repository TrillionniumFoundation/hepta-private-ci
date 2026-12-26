from itertools import combinations, product
import socket
import unittest
from ..direct_flight_delta.codec import HEAD, indices, packet as fixed
from .rank import TOTAL, TAGS, OPTIONS, restore, number, packet, read
from .workers import Channel


def short_cases():
    count = 0
    for length in (1, 2):
        for bits in combinations(range(128), length):
            for v in product(range(1, 8), repeat=length):
                delta = sum(x << (3*i) for i, x in zip(bits, v, strict=True))
                body = packet(1, delta)
                if read(1, body) != delta or len(body) != 3+length:
                    raise ValueError("short case")
                count += 1
    return count


class Rank(unittest.TestCase):
    def test_short(self):
        self.assertEqual(short_cases(), TOTAL[1]+TOTAL[2])

    def test_every_shell(self):
        for n, maximum in enumerate(TOTAL):
            for value in {0, maximum//2, maximum-1}:
                d = restore(n, value)
                self.assertEqual(indices(d).bit_count(), n)
                self.assertEqual(number(d, indices(d)), value)
                body = packet(576, d)
                self.assertEqual(read(576, body), d)
                self.assertEqual(len(body), 3+OPTIONS[n][1])
                self.assertLessEqual(len(body), len(fixed(576, d)))
                self.assertRaises(ValueError, read, 576, body[:-1])
                self.assertRaises(ValueError, read, 576, body+bytes(1))
            self.assertRaises(ValueError, restore, n, maximum)
        self.assertEqual(len(TAGS), 256)

    def test_messages(self):
        self.assertRaises(ValueError, read, 2, packet(1, 34))
        self.assertRaises(ValueError, read, 2, HEAD.pack(2, 4)+bytes([255]))
        self.assertRaises(ValueError, packet, 577, 1)
        n = next(i for i, (_, width, _) in enumerate(OPTIONS) if width == 48)
        self.assertRaises(ValueError, read, 1, HEAD.pack(1, OPTIONS[n][0])+bytes(48))

    def test_socket_order(self):
        a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        with a, b:
            link = Channel(a, 1, 0, {}, "rank")
            b.sendall(packet(1, 1))
            self.assertEqual(link.accept(1, 2), 3)
            self.assertEqual(b.recv(2), bytes([0, 1]))
            b.sendall(packet(1, 1))
            self.assertRaises(ValueError, link.accept, 2, 3)
            self.assertEqual(link.stats["applied"], 1)
