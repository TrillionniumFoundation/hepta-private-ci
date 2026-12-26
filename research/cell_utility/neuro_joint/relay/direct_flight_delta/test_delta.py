from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .codec import HEAD, ACK, packet, read, combine, Receiver, MAX
from .exhaustive import fixtures, exhaustive, random_walk
from .kernel import verify
from .build import build
from ..direct_flight_stream.state import merge
from ..direct_flight_credit.replay import update


class Delta(unittest.TestCase):
    def test_masks(self):
        out = exhaustive()
        for key in ("active_clear", "distinct_partial", "nonmonotone"):
            self.assertGreater(out[key], 0)
        self.assertEqual(out["positions"], 128*7)
        a, b, *peers = combine(5, (2, 0, 3, 0, 0, 0, 0, 0))
        self.assertEqual((a, b, peers[:3]), (6, 3, [1, 3, 0]))
        # Duplicate changes must not cancel.
        self.assertEqual(combine(0, (2, 2)+(0,)*6)[0], 2)
        self.assertEqual(2 ^ 2, 0)

    def test_faults(self):
        good = packet(1, 7)
        for malformed in (b"", good[:-1], good+b"x", good[:-1]+b"\x80", HEAD.pack(1, 255)+bytes(48),
                          HEAD.pack(1, 38)+bytes(48), HEAD.pack(1, 1)+bytes(2),
                          HEAD.pack(1, 2)+(1+(1 << 10)).to_bytes(3, "little")):
            self.assertRaises(ValueError, read, 1, malformed)
        self.assertRaises(ValueError, packet, 0, 1)
        self.assertRaises(ValueError, packet, 1, MAX+1)
        self.assertRaises(ValueError, read, 2, good)
        self.assertRaises(ValueError, read, 0, HEAD.pack(0, 0))
        x = Receiver()
        self.assertRaises(ValueError, x.deliver, packet(2, 1), 0)
        self.assertEqual(x.deliver(good, 1), (6, ACK.pack(1)))
        self.assertRaises(ValueError, x.deliver, good, 6)
        self.assertEqual(x.deliver(packet(2, 4), 6, returned=False), (2, None))
        self.assertEqual((x.applied, x.confirmed), (2, 1))
        self.assertRaises(ValueError, x.deliver, packet(3, 1), 2)

    def test_limits(self):
        a, change = 1, 2
        self.assertNotEqual(a ^ change, 0 ^ change)  # different prior
        self.assertNotEqual(a ^ change, a ^ change ^ change)  # duplicate install
        shared, _, *down = combine(a, (0, change)+(0,)*6)
        self.assertEqual(down[1], 0)
        self.assertNotEqual(a ^ down[1], shared)  # ignores sender's provisional state
        # A clear from an old positive must be supplied.
        self.assertNotEqual(combine(1, (0,)*8)[0], 0)
        # A conflicting positive and full-zero on common base 0 cannot
        # be distinguished from that positive alone after projection.
        self.assertEqual(combine(0, (1, 0)+(0,)*6)[0], 1)
        self.assertRaises(ValueError, merge, [{0: 1}, {0: 8}])
        self.assertEqual(update(0, {0: 8}), update(0, {}))
        self.assertEqual(merge([{0: 1}, {}]), {0: 1})

    def test_stream(self):
        totals = random_walk()
        self.assertLessEqual(totals["packed_up"], totals["filtered_up"])
        self.assertLessEqual(totals["filtered_up"], totals["old_up"])
        self.assertLessEqual(totals["individual_down"], totals["packed_down"])
        self.assertLessEqual(totals["packed_down"], totals["old_down"])

    def test_native(self):
        with TemporaryDirectory() as tmp:
            _, calls, _, _ = build(Path(tmp))
            self.assertEqual(verify(calls, fixtures()), {"per_backend": 4098, "bad_shapes": 6})
