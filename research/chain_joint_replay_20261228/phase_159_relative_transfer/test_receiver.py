"""Only synthetic protocol examples. No model/checkpoint, network, or timing tests."""
from hashlib import sha256
import importlib.util
from itertools import product
from pathlib import Path
import sqlite3
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('receiver', Path(__file__).with_name('receiver.py'))
r = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = r
spec.loader.exec_module(r)
P, F = r.TOP1, r.RESTORE


def fixture(layout=1, shift=0, extra=0, first=None, last=(-3, -3, -3)):
    # Two nonzero rows, all other positions neutral. Independent streaming encoder.
    rows = [(0, 0, 0)] * 257
    rows[0] = first if first is not None else (2 + shift, 3 + shift + extra, 4 + shift)
    rows[-1] = last
    offsets = b''.join(struct.pack('<h', row[0]) for row in rows)
    raw = b''.join(struct.pack('<h', item) for row in (rows if layout else zip(*rows))
                   for item in row)
    data = bytearray()
    spare = bits = 0
    for x, y, z in rows:
        for value in (y - x, z - x):
            spare |= (value + 65535) << bits
            bits += 17
            while bits >= 8:
                data.append(spare & 255)
                spare >>= 8
                bits -= 8
    if bits:
        data.append(spare)
    return package(layout, raw, bytes(data), offsets)


def package(layout, raw, body, offset):
    head = (b'G17A' + bytes((layout, 3)) + struct.pack('<HHH', 257, 1093, 514) +
            b''.join(sha256(b).digest() for b in (raw, body, offset)))
    pins = r.Pins(sha256(head).hexdigest(), sha256(raw).hexdigest())
    return pins, {'manifest': head, 'body': body, 'offset': offset}, raw


def row(x=0):
    return [x] + [0] * 255 + [8]


class Local(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'g17a.sqlite'
        self.rx = r.Receiver(self.path)
        self.a = fixture()

    def load(self, sample, level=F):
        pins, pieces, _ = sample
        needs = []
        while (need := self.rx.next_part(pins, level)) is not None:
            self.assertLess(len(needs), 3)
            needs.append(need)
            self.assertTrue(self.rx.accept(pins, need.kind, pieces[need.kind]))
        return needs

    def test_staged_top1_and_explicit_upgrade(self):
        p, parts, raw = self.a
        with self.assertRaises(r.NotReady):
            self.rx.accept(p, 'body', parts['body'])
        self.assertTrue(self.rx.accept(p, 'manifest', parts['manifest']))
        with self.assertRaises(r.NotReady):
            self.rx.accept(p, 'offset', parts['offset'])
        self.assertFalse(self.rx.accept(p, 'manifest', parts['manifest']))
        self.assertEqual([n.kind for n in self.load(self.a, P)], ['body'])
        with self.assertRaises(r.NotReady):
            self.rx.open_current(p, P)
        with self.assertRaises(r.NotReady):
            self.rx.select(p, F, expected=None)
        one = self.rx.select(p, P, expected=None)
        self.assertEqual(self.rx.select(p, P, expected=one), one)
        first = self.rx.open_current(p, P)
        self.assertFalse(first.original_verified)
        with self.assertRaises(r.NotReady):
            first.original()
        self.assertEqual([first.top1(row(x)) for x in (-1, 0, 1)], [0, 0, 2])
        self.assertEqual([n.kind for n in self.load(self.a)], ['offset'])
        with self.assertRaises(r.NotReady):
            self.rx.open_current(p, F)
        two = self.rx.select(p, F, expected=one)
        snap = r.Receiver(self.path, readonly=True).open_current(p, F, revision=two.revision)
        self.assertTrue(snap.original_verified)
        self.assertEqual(snap.original(), raw)
        self.assertFalse(first.original_verified)
        three = self.rx.select(p, P, expected=two)
        self.assertFalse(self.rx.open_current(p, P, revision=three.revision).original_verified)

    def test_wire_arithmetic_and_layout_reuse(self):
        p, _, raw = self.a
        needs = self.load(self.a)
        self.assertEqual([i.framed_bytes for i in needs], [148, 1133, 554])
        self.assertEqual(sum(n.framed_bytes for n in needs[:2]), 1281)
        self.assertEqual(sum(n.framed_bytes for n in needs), 1835)
        self.assertEqual(len(raw) + r.FRAME, 1582)
        old = self.rx.select(p, F, expected=None)
        other = fixture(layout=0)
        self.assertNotEqual(raw, other[-1])
        self.assertEqual([n.kind for n in self.load(other)], ['manifest'])
        self.rx.select(other[0], F, expected=old)
        snap = self.rx.open_current(other[0], F)
        self.assertEqual(snap.layout, 0)
        self.assertEqual(snap.original(), other[-1])

    def test_cross_version_cache_roles(self):
        self.load(self.a)
        b = fixture(shift=4)      # same differences, new offset
        c = fixture(extra=3)      # same base, new body
        d = fixture(shift=4, extra=3)
        self.assertEqual([n.kind for n in self.load(b, P)], ['manifest'])
        self.assertEqual([n.kind for n in self.load(b)], ['offset'])
        self.assertEqual([n.kind for n in self.load(c)], ['manifest', 'body'])
        self.assertEqual([n.kind for n in self.load(d)], ['manifest'])
        last = None
        for case in (self.a, b, c, d, self.a):
            last = self.rx.select(case[0], F, expected=last)
            self.assertEqual(self.rx.open_current(case[0], F).original(), case[-1])

    def test_explicit_return_and_stale_selection(self):
        p, _, raw = self.a
        self.load(self.a)
        former = self.rx.select(p, F, expected=None)
        b = fixture(shift=4)
        self.load(b, P)
        with self.assertRaises(r.NotReady):
            self.rx.select(b[0], F, expected=former)
        self.assertEqual(self.rx.open_current(p, F).original(), raw)
        now = r.Receiver(self.path).select(b[0], P, expected=former)
        with self.assertRaises(r.Stale):
            self.rx.select(p, F, expected=former)
        with self.assertRaises(r.NotReady):
            self.rx.open_current(p, F)
        rollback = self.rx.select(p, F, expected=now)
        self.assertEqual(rollback.revision, 3)
        with self.assertRaises(r.Stale):
            self.rx.open_current(p, F, revision=1)
        self.assertEqual(self.rx.open_current(p, F, revision=3).original(), raw)

    def test_ties_signed_boundaries_and_feature_contract(self):
        last = None
        for first, expected in [((-32768, 32767, 32767), 1), ((32767, -32768, -32768), 0),
                                ((1, 1, -1), 0), ((1, -1, 1), 0), ((0, 0, 0), 0)]:
            test = fixture(first=first)
            self.load(test, F)
            last = self.rx.select(test[0], F, expected=last)
            view = self.rx.open_current(test[0], F)
            self.assertEqual(view.original(), test[-1])
            self.assertEqual(view.top1(row(8)), expected)
        for value in [row()[:-1], row() + [0], row()[:-1] + [7], row(False), row(0.0), row(-9)]:
            with self.assertRaises(r.Invalid):
                view.top1(value)

    def test_all_orderings_and_last_packed_field(self):
        orderings = set()
        current = None
        for triple in product(range(-1, 2), repeat=3):
            rank = tuple(sorted(set(triple)).index(x) for x in triple)
            if rank in orderings:
                continue
            orderings.add(rank)
            case = fixture(first=triple)
            self.load(case, P)
            current = self.rx.select(case[0], P, expected=current)
            self.assertEqual(self.rx.open_current(case[0], P).top1(row(1)), triple.index(max(triple)))
        self.assertEqual(len(orderings), 13)
        case = fixture(last=(-32768, -32768, 32767))
        self.assertEqual(case[1]['body'][-1], 3)
        self.load(case)
        self.rx.select(case[0], F, expected=current)
        view = self.rx.open_current(case[0], F)
        self.assertEqual(view.top1(row()), 2)
        self.assertEqual(view.original(), case[2])

    def test_pinned_identity_and_manifest_contract(self):
        p, parts, _ = self.a
        head = parts['manifest']
        other = r.Pins(p.manifest_sha256, '0' * 64)
        with self.assertRaises(r.Invalid):
            self.rx.accept(other, 'manifest', head)
        with self.assertRaises(r.Invalid):
            self.rx.accept(p, 'manifest', fixture(layout=0)[1]['manifest'])
        for bad in (head[:-1], head + b'\0', b'G17B' + head[4:], head[:4] + b'\2' + head[5:],
                    head[:5]+b'\4'+head[6:], head[:10] + b'\0\0' + head[12:]):
            pin = r.Pins(sha256(bad).hexdigest(), p.original_sha256)
            with self.assertRaises(r.Invalid):
                self.rx.accept(pin, 'manifest', bad)
            self.assertEqual(self.rx.next_part(pin, P).kind, 'manifest')
        self.load(self.a)
        with self.assertRaises(r.Invalid):
            self.rx.next_part(other, P)

    def test_noncanonical_or_unrepresentable_body(self):
        _, parts, raw = self.a
        tail = parts['body']
        cases = [tail[:-1] + bytes([tail[-1] | 4])]
        for first in [(131071, 65535), (0, 131070), (65534, 131070)]:
            # 17-bit fields may individually fit yet have an impossible joint span.
            packed = (int.from_bytes(tail, 'little') >> 34) << 34
            cases.append((packed + first[0] + (first[1] << 17)).to_bytes(1093, 'little'))
        for body in cases:
            p, objects, _ = package(1, raw, body, parts['offset'])
            self.rx.accept(p, 'manifest', objects['manifest'])
            with self.assertRaises(r.Invalid):
                self.rx.accept(p, 'body', body)
            self.assertEqual(self.rx.next_part(p, P).kind, 'body')

    def test_offsets_and_original_are_separate_checks(self):
        _, parts, raw = self.a
        for offset in (fixture(shift=4)[1]['offset'], struct.pack('<h', 32767) + parts['offset'][2:]):
            case = package(1, raw, parts['body'], offset)
            self.load(case, P)
            with self.assertRaises(r.Invalid):
                self.rx.accept(case[0], 'offset', offset)
            self.assertEqual(self.rx.next_part(case[0], F).kind, 'offset')
            self.assertIsNone(self.rx.next_part(case[0], P))
        # Two parts already present in cache cannot substitute for a checked original.
        self.load(fixture(shift=4))
        mixed = package(1, raw, parts['body'], fixture(shift=4)[1]['offset'])
        with self.assertRaises(r.Invalid):
            self.rx.select(mixed[0], F, expected=None)

    def test_reopen_rechecks_bytes_and_repairs_only_missing_role(self):
        p, parts, raw = self.a
        self.load(self.a)
        pin = self.rx.select(p, F, expected=None)
        for role in ('manifest', 'body', 'offset'):
            with sqlite3.connect(self.path) as db:
                db.execute('UPDATE parts SET payload=? WHERE role=?', (b'', role))
            db.close()
            viewer = r.Receiver(self.path, readonly=True)
            with self.assertRaises(r.NotReady):
                viewer.open_current(p, F)
            self.assertEqual(viewer.next_part(p, F).kind, role)
            with self.assertRaises(PermissionError):
                viewer.accept(p, role, parts[role])
            with self.assertRaises(r.Invalid):
                self.rx.accept(p, role, parts[role][:-1])
            self.assertTrue(self.rx.accept(p, role, parts[role]))
            view = viewer.open_current(p, F)
            self.assertEqual(view.selection, pin)
            self.assertEqual(view.original(), raw)

    def test_interrupted_commit_and_restart(self):
        def interrupted(fn):
            def run(*args):
                fn(*args)
                raise InterruptedError('test boundary before commit')
            return run

        self.load(self.a)
        old = self.rx.select(self.a[0], F, expected=None)
        case = fixture(extra=7)
        p, parts, _ = case
        self.rx.accept(p, 'manifest', parts['manifest'])
        with patch.object(r, '_store', interrupted(r._store)):
            with self.assertRaises(InterruptedError):
                self.rx.accept(p, 'body', parts['body'])
        self.assertEqual(r.Receiver(self.path).next_part(p, F).kind, 'body')
        self.load(case)
        with patch.object(r, '_publish', interrupted(r._publish)):
            with self.assertRaises(InterruptedError):
                self.rx.select(p, F, expected=old)
        after = r.Receiver(self.path)
        self.assertEqual(after.open_current(old.pins, F).selection, old)
        self.assertIsNone(after.next_part(p, F))
        self.assertEqual(after.select(p, F, expected=old).revision, 2)


if __name__ == '__main__':
    unittest.main()
