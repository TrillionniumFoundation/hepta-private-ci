"""Durability ordering controls without model data, entropy or new worlds."""
from pathlib import Path
import os
import stat
import tempfile
import unittest
from unittest.mock import patch
import fresh_io


class DurabilityTests(unittest.TestCase):
    def test_file_sync_precedes_parent_sync_and_return(self):
        with tempfile.TemporaryDirectory() as directory:
            events, original = [], os.fsync
            def observed(fd):
                events.append("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")
                original(fd)
            path = Path(directory)/"sealed.json"
            with patch("fresh_io.os.fsync", side_effect=observed):
                fresh_io.write(path, {"sealed":True})
                events.append("returned")
            self.assertEqual(events, ["file","directory","returned"])
            self.assertEqual(path.read_bytes(), b'{"sealed":true}\n')

    def test_sync_failure_prevents_caller_continuation_and_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"sealed.json"
            events = []
            with patch("fresh_io.os.fsync", side_effect=OSError("durability refused")):
                with self.assertRaises(OSError):
                    fresh_io.write(path, {"sealed":True})
                    events.append("new_graph_started")
            self.assertEqual(events, [])
            previous = path.read_bytes()
            with self.assertRaises(FileExistsError):
                fresh_io.write(path, {"replacement":True})
            self.assertEqual(path.read_bytes(), previous)


if __name__ == "__main__":
    unittest.main()
