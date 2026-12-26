from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from host_hia import Readout, packet, BOUND
from native_host import NativeController
from host import LEARN, SHADOW

USER = dict(kind="user", seq=0, cues=["flight"])
ANSWER = dict(kind="assistant", seq=1, action="reply", parallel=False)


class TestNativeHost(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.now = 150
        self.mock = Readout.__new__(Readout)
        self.mock.classes = 15
        self.owner = NativeController(Path(self.directory.name)/"host", "airline",
                                      readout=self.mock, create=True, clock=lambda: self.now)
        self.addCleanup(self.owner.close)
        self.key = "1"*64
        self.train = self.owner.grant(self.key, LEARN, approved=True, until=170)
        self.preview = self.owner.grant(self.key, SHADOW, approved=True, until=180)

    def exercise(self):
        s = self.owner.start(self.key, "2"*64, 0, learn=self.train)
        self.assertIsNone(s.push(USER))
        self.assertIsNone(s.push(ANSWER))
        self.assertEqual(s.finish(success=True), "learned")

    def test_expiry_and_current_lease(self):
        self.exercise()
        s = self.owner.start(self.key, "3"*64, 0, shadow=self.preview)
        self.now = 170
        with self.assertRaises(ValueError):
            s.push(USER)
        self.assertFalse(self.owner._store._read()[2].any())
        fresh = self.owner.start(self.key, "4"*64, 0, shadow=self.preview)
        self.assertIsNone(fresh.push(USER))
        self.assertEqual(fresh.finish(success=False), "observed")
        self.now = 180
        with self.assertRaises(PermissionError):
            self.owner.version(self.key, self.preview)

    def test_duplicate_and_withdraw(self):
        self.exercise()
        s = self.owner.start(self.key, "3"*64, 0, shadow=self.preview)
        with patch.object(self.mock, "decide", return_value=0) as call:
            result = s.push(USER)
            self.assertEqual(result.label, "reply")
            self.assertEqual(result, s.push(USER))
            self.assertEqual(call.call_count, 1)
        self.assertEqual(self.owner.withdraw(self.key), 2)
        with self.assertRaises(PermissionError):
            s.push(ANSWER)
        self.assertFalse(self.owner._store._read()[2].any())

    def test_native_failure_is_terminal(self):
        self.exercise()
        s = self.owner.start(self.key, "5"*64, 0, shadow=self.preview, learn=self.train)
        before = self.owner.version(self.key, self.preview)
        with patch.object(self.mock, "decide", side_effect=ValueError("backend error")):
            with self.assertRaisesRegex(ValueError, "backend error"):
                s.push(USER)
        with self.assertRaises(ValueError):
            s.finish(success=True)
        self.assertEqual(before, self.owner.version(self.key, self.preview))

    def test_purposes_and_projection(self):
        with self.assertRaises(ValueError):
            self.owner.grant(self.key, LEARN, until=190)
        with self.assertRaises(PermissionError):
            self.owner.start(self.key, "4"*64, 0, learn=self.preview)
        a = self.owner.start(self.key, "7"*64, 0, learn=self.train)
        with self.assertRaises(ValueError):
            a.push(dict(USER, free_text="blocked"))
        with self.assertRaises(ValueError):
            a.push(USER)

    def test_packet_contract(self):
        x = np.ones(65, np.int64)
        w = np.zeros((15, 65), np.int64)
        self.assertEqual(len(packet(x, w, 15)), 3969)
        with self.assertRaises(ValueError):
            packet(x, w, 16)
        w[1, 1] = BOUND+1
        with self.assertRaises(ValueError):
            packet(x, w, 15)
