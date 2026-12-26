from contextlib import ExitStack
import shutil
import unittest

import numpy as np
from scipy import sparse

from ... import low
from . import study, wire

VERSION = bytes(range(32))


def fixtures():
    x = sparse.csr_matrix([[.25, 0., .5, 1.], [.25, 0., .5, 1.],
                           [.125, .25, 0., 1.], [0., .75, 0., 1.]])
    labels = np.array([0, 0, 1, 1])
    return x, labels, np.eye(2)[labels]


def replace_header(packet, field, value):
    parts = list(wire.HEADER.unpack_from(packet))
    parts[field] = value
    return wire.HEADER.pack(*parts)+packet[wire.HEADER.size:]


class Frames(unittest.TestCase):
    def setUp(self):
        x, labels, _ = fixtures()
        self.ledger = wire.Ledger(x, labels, 2, VERSION)
        self.small, self.full = (wire.encode(x, labels, 0, 1, VERSION, flag) for flag in (True, False))

    def test_all_input_validation(self):
        for frame in (self.small, self.full):
            damaged = [frame[:-1], frame+b"0", b"", bytearray(frame)]
            for key, replacement in enumerate((b"XXXX", bytes(32), 0, 4, 5, 2, 0)):
                damaged.append(replace_header(frame, key, replacement))
            damaged.append(replace_header(frame, 5, 1))
            damaged.append(replace_header(frame, 3, 2))
            for value in (np.nan, np.inf, -1., .875):
                damaged.append(frame[:-8]+np.float64(value).tobytes())
            for case in damaged:
                with self.assertRaises(ValueError):
                    self.ledger.parse(case)
            self.assertEqual(self.ledger.next, 1)
            self.assertFalse(self.ledger.seen.any())

    def test_unsorted_duplicate_or_large_indices(self):
        offset = wire.HEADER.size
        for ids in ([0, 0, 3], [0, 2, 2], [2, 0, 3], [0, 2, 4], [0, 2, 65535]):
            packet = self.small[:offset]+np.array(ids, dtype="<u2").tobytes()+self.small[offset+6:]
            with self.assertRaises(ValueError):
                self.ledger.parse(packet)
        frame = self.small[:-8]+np.float64(0.).tobytes()
        with self.assertRaises(ValueError):
            self.ledger.parse(frame)

    def test_dense_and_sparse_have_same_native_input(self):
        self.assertEqual(len(self.small), wire.HEADER.size+3*10)
        self.assertEqual(len(self.full), wire.HEADER.size+4*8)
        for a, b in zip(self.ledger.parse(self.small).dense32(4, 2),
                        self.ledger.parse(self.full).dense32(4, 2), strict=True):
            np.testing.assert_array_equal(a, b)
            self.assertEqual(a.dtype, np.float32)


@unittest.skipUnless(shutil.which("cc"), "requires a C compiler")
class Receiver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.fn = stack.enter_context(low.kernel())

    def test_repeated_id_and_identical_distinct_sources(self):
        x, labels, target = fixtures()
        for compact in (False, True):
            receiver = study.start_receiver(x, target, labels, VERSION)
            first = wire.encode(x, labels, 0, 1, VERSION, compact)
            receiver.accept(first, self.fn)
            before = [a.copy() for a in (receiver.gram, receiver.rhs, receiver.state.r,
                                         receiver.state.w, receiver.ledger.seen)]
            for bad in (first, wire.encode(x, labels, 0, 2, VERSION, compact),
                        wire.encode(x, labels, 1, 2, bytes(32), compact)):
                with self.assertRaises(ValueError):
                    receiver.accept(bad, None)
            self.assertEqual(receiver.ledger.next, 2)
            for saved, current in zip(before, (receiver.gram, receiver.rhs, receiver.state.r,
                                               receiver.state.w, receiver.ledger.seen), strict=True):
                np.testing.assert_array_equal(current, saved)
            receiver.accept(wire.encode(x, labels, 1, 2, VERSION, compact), self.fn)
            self.assertEqual(receiver.ledger.next, 3)
            expected = study.start_receiver(x[2:], target[2:], labels[2:], VERSION)
            np.testing.assert_allclose(receiver.gram, expected.gram, atol=1e-15)
            np.testing.assert_allclose(receiver.rhs, expected.rhs, atol=1e-15)
            np.testing.assert_allclose(receiver.state.w, expected.state.w, atol=2e-6)

    def test_native_pivot_and_cache_failure_leave_no_partial_change(self):
        x, labels, target = fixtures()
        for compact in (False, True):
            for corrupt in ("pivot", "gram", "shape"):
                r = study.start_receiver(x, target, labels, VERSION)
                if corrupt == "pivot":
                    r.state.r[0, 0] = .125
                elif corrupt == "shape":
                    r.state.r.shape = (2, 8)
                else:
                    r.gram[0, 0] = 0.
                packet = wire.encode(x, labels, 0, 1, VERSION, compact)
                old = [a.copy() for a in (r.gram, r.rhs, r.state.r, r.state.w, r.ledger.seen)]
                with self.assertRaises((ValueError, ArithmeticError, np.linalg.LinAlgError)):
                    r.accept(packet, None if corrupt == "shape" else self.fn)
                for value, saved in zip((r.gram, r.rhs, r.state.r, r.state.w, r.ledger.seen),
                                        old, strict=True):
                    np.testing.assert_array_equal(value, saved)
                self.assertEqual(r.ledger.next, 1)

    def test_native_boundary_canaries(self):
        # Execute the registered kernel only with full, correctly sized buffers.
        for width in (1, 2, 7, 128, 769):
            marker = np.float32(-111.25)
            r = np.full(width**2+64, marker, dtype=np.float32)
            x = np.full(width+64, marker, dtype=np.float32)
            core, row = r[32:-32].reshape(width, width), x[32:-32].reshape(1, width)
            core[:] = np.eye(width, dtype=np.float32)
            row[:] = np.float32(.01)
            self.assertEqual(self.fn(core, row, width), 0)
            for buf in (r, x):
                self.assertTrue(np.all(buf[:32] == marker) and np.all(buf[-32:] == marker))

    def test_numerical_step_equality(self):
        x, labels, target = fixtures()
        receipt = study.compare_steps(self.fn, x, labels, target, x, np.array([3, 2, 1, 0]), VERSION)
        self.assertEqual(receipt["exact_steps"], 4)
        self.assertEqual(receipt["gram_elements"], dict(dense=4*16, sparse=3*9+4))
