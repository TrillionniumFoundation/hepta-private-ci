"""Synthetic framing controls. No fixture download or model access."""
from hashlib import sha256
import json
import struct
import unittest

from pen_transport import BASE, HEAD, MAGIC, OFFSET, Release, restore_single, single_file, split


def sample(body=1.0, weight=0.25):
    return MAGIC + struct.pack("<f", body) * 2174 + struct.pack("<f", weight) * 490


def pin(raw):
    return sha256(raw).digest()


class Transport(unittest.TestCase):
    def test_exact(self):
        for value in [0.0, -0.0, 1.0, 0.125, -0.5, 2**-120]:
            raw = sample(weight=value)
            self.assertEqual(split(raw, pin(raw)).restore(pin(raw)), raw)

    def test_headers(self):
        raw = sample()
        r = split(raw, pin(raw))
        for payload, name, count in [(r.base, "weight", 2174), (r.head, "head", 490)]:
            n, = struct.unpack("<Q", payload[:8])
            self.assertEqual(n % 8, 0)
            self.assertEqual(json.loads(payload[8:8 + n]), {
                name: {"shape": [count], "dtype": "F32", "data_offsets": [0, 4 * count]},
            })
            self.assertEqual(len(payload), 8 + n + count * 4)

    def test_head_only(self):
        base, child = sample(), sample(weight=-0.125)
        a, b = split(base, pin(base)), split(child, pin(child))
        self.assertEqual(b.changed(a), {HEAD: b.head})
        self.assertEqual(a.base, b.base)
        self.assertEqual(Release(a.base, b.head).restore(pin(child)), child)
        self.assertEqual(len(b.head), 2032)
        self.assertEqual(b.head[-1960:], child[OFFSET:])

    def test_body_only(self):
        base, child = sample(), sample(body=2.0)
        a, b = split(base, pin(base)), split(child, pin(child))
        self.assertEqual(b.changed(a), {BASE: b.base})
        self.assertEqual(Release(b.base, a.head).restore(pin(child)), child)

    def test_both_and_reopen(self):
        base, child = sample(), sample(body=2.0, weight=0.5)
        a, b = split(base, pin(base)), split(child, pin(child))
        self.assertEqual(b.changed(a), b.files())
        self.assertEqual(b.changed(split(child, pin(child))), {})

    def test_single_file(self):
        raw = sample()
        wire = single_file(raw, pin(raw))
        self.assertEqual(restore_single(wire, pin(raw)), raw)
        self.assertEqual(len(wire), 10736)
        self.assertEqual(sum(map(len, split(raw, pin(raw)).files().values())), len(wire) + 72)


if __name__ == "__main__":
    unittest.main()
