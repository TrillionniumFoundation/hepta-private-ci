"""Publication failure and concurrent-writer checks for the finite-model runner."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import qualify


class PublicationTests(unittest.TestCase):
    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            original = b'{"original": true}\n'
            output.write_bytes(original)
            with self.assertRaises(FileExistsError):
                qualify.publish_create_only(output, {"replacement": True})
            self.assertEqual(output.read_bytes(), original)
            self.assertEqual(list(Path(directory).iterdir()), [output])

    def test_two_concurrent_publishers_have_one_complete_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            barrier = threading.Barrier(2)
            real_link = qualify.os.link

            def rendezvous_link(source, destination):
                barrier.wait(timeout=10)
                return real_link(source, destination)

            def attempt(writer):
                value = {"writer": writer, "payload": [writer] * 1024}
                try:
                    qualify.publish_create_only(output, value)
                    return "published", value
                except FileExistsError:
                    return "already-exists", value

            with patch.object(qualify.os, "link", side_effect=rendezvous_link):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    results = list(executor.map(attempt, (1, 2)))
            self.assertEqual(sorted(row[0] for row in results), ["already-exists", "published"])
            winner = next(row[1] for row in results if row[0] == "published")
            self.assertEqual(json.loads(output.read_bytes()), winner)
            self.assertEqual(list(Path(directory).iterdir()), [output])

    def test_link_failure_leaves_no_result_or_staging_files(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            with patch.object(qualify.os, "link", side_effect=OSError("injected publication failure")):
                with self.assertRaisesRegex(OSError, "injected publication failure"):
                    qualify.publish_create_only(output, {"value": 1})
            self.assertFalse(output.exists())
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_nonfinite_json_refuses_before_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            with self.assertRaises(ValueError):
                qualify.publish_create_only(output, {"value": float("nan")})
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_programmatic_run_refuses_existing_result_before_computation(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            output.write_bytes(b"original")
            with patch.object(qualify.time, "monotonic_ns", side_effect=AssertionError("computation began")):
                with self.assertRaises(FileExistsError):
                    qualify.run(output)
            self.assertEqual(output.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
