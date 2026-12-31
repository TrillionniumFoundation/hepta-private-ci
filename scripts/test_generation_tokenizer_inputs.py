"""Actual physical-input checks, including the regular-to-FIFO open window."""

import importlib.util
import os
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "generation_descriptor_target",
    Path(__file__).with_name("generation_tokenizer_artifact.py"),
)
OWNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OWNER)


class PhysicalInputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-generation-inputs-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.path = self.root / "input"
        self.bytes = bytes(range(251)) * 257
        self.path.write_bytes(self.bytes)
        self.expected = OWNER.digest(self.bytes)
        self.old_alarm = signal.signal(signal.SIGALRM, self.timeout)
        self.addCleanup(signal.signal, signal.SIGALRM, self.old_alarm)
        self.addCleanup(signal.alarm, 0)

    @staticmethod
    def timeout(_signal, _frame):
        raise TimeoutError("physical input opened a blocking replacement")

    def read(self):
        return OWNER.physical_observation(self.path, len(self.bytes), self.expected)

    def test_complete_regular_bytes_and_existing_inventory(self):
        original, identity = self.read()
        self.assertEqual(original, self.bytes)
        self.assertEqual(identity, OWNER.physical_identity(self.path.lstat()))
        custody = OWNER.PhysicalInputs()
        self.assertEqual(
            custody.read(self.path, len(self.bytes), self.expected), self.bytes
        )
        custody.verify()

    def test_existing_fifo_directory_and_symlink_refuse(self):
        fifo, link = self.root / "fifo", self.root / "symlink"
        os.mkfifo(fifo, 0o600)
        link.symlink_to(self.path)
        for path in (fifo, self.root, link):
            with self.subTest(path=path), self.assertRaises(ValueError):
                OWNER.physical_observation(path, len(self.bytes), self.expected)

    def test_fifo_replacement_between_observation_and_open_is_nonblocking(self):
        original_open = os.open

        def raced(path, flags, *args, **kwargs):
            self.assertEqual(Path(path), self.path)
            self.path.rename(self.root / "retained-original")
            os.mkfifo(self.path, 0o600)
            return original_open(path, flags, *args, **kwargs)

        signal.alarm(3)
        with (
            patch.object(OWNER.os, "open", side_effect=raced),
            self.assertRaisesRegex(ValueError, "descriptor changed"),
        ):
            self.read()

    def test_symlink_replacement_between_observation_and_open_is_not_followed(self):
        original_open = os.open

        def raced(path, flags, *args, **kwargs):
            retained = self.root / "retained-original"
            self.path.rename(retained)
            self.path.symlink_to(retained)
            return original_open(path, flags, *args, **kwargs)

        signal.alarm(3)
        with (
            patch.object(OWNER.os, "open", side_effect=raced),
            self.assertRaises(OSError),
        ):
            self.read()

    def test_same_bytes_do_not_replace_original_inode(self):
        custody = OWNER.PhysicalInputs()
        custody.read(self.path, len(self.bytes), self.expected)
        self.path.rename(self.root / "retained-original")
        self.path.write_bytes(self.bytes)
        with self.assertRaisesRegex(ValueError, "identity changed"):
            custody.verify()


if __name__ == "__main__":
    unittest.main()
