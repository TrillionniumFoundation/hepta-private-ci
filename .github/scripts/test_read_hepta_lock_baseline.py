"""Exercise the reviewed lock reader with real API-shaped blob responses."""

import argparse
import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def make_suite(reader, baseline):
    if len(baseline) != 420194 or hashlib.sha256(baseline).hexdigest() != (
        "40d958761bb6574b008a804ff4c025fbfa498ac16c7a276ea0545c8e52b0f3d4"
    ):
        raise ValueError("The test input must be the original reviewed lock file")
    response = {
        "sha": "6fbb0f259f88561dcbd4d8800760a3eb4bb0ed77",
        "size": len(baseline),
        "encoding": "base64",
        "content": base64.b64encode(baseline).decode("ascii"),
    }

    class ReviewedLockReaderTests(unittest.TestCase):
        def run_reader(self, payload, existing=None):
            with tempfile.TemporaryDirectory(prefix="reviewed lock ") as temporary:
                root = Path(temporary)
                source = root / "response.json"
                output = root / "reviewed-before.lock"
                source.write_bytes(payload)
                if existing is not None:
                    output.write_bytes(existing)
                result = subprocess.run(
                    [
                        sys.executable,
                        str(reader),
                        "--response",
                        str(source),
                        "--output",
                        str(output),
                    ],
                    cwd=root,
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
                body = output.read_bytes() if output.exists() else None
                return result, body

        def test_reads_exact_blob_outside_a_git_checkout(self):
            result, body = self.run_reader(json.dumps(response).encode())
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            self.assertEqual(body, baseline)

        def test_reads_line_wrapped_github_base64(self):
            wrapped = copy.deepcopy(response)
            encoded = wrapped["content"]
            wrapped["content"] = (
                "\n".join(
                    encoded[offset : offset + 60]
                    for offset in range(0, len(encoded), 60)
                )
                + "\n"
            )
            result, body = self.run_reader(json.dumps(wrapped).encode())
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            self.assertEqual(body, baseline)

        def test_rejects_wrong_blob_metadata_before_writing(self):
            for field, value in (
                ("sha", "0" * 40),
                ("size", len(baseline) + 1),
                ("encoding", "utf-8"),
                ("content", None),
            ):
                with self.subTest(field=field):
                    wrong = copy.deepcopy(response)
                    wrong[field] = value
                    result, body = self.run_reader(json.dumps(wrong).encode())
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIsNone(body)

        def test_rejects_tampered_bytes_with_original_metadata(self):
            wrong = copy.deepcopy(response)
            damaged = bytearray(baseline)
            damaged[len(damaged) // 2] ^= 1
            wrong["content"] = base64.b64encode(damaged).decode("ascii")
            result, body = self.run_reader(json.dumps(wrong).encode())
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(body)

        def test_rejects_invalid_base64(self):
            wrong = copy.deepcopy(response)
            wrong["content"] = "!" + wrong["content"]
            result, body = self.run_reader(json.dumps(wrong).encode())
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(body)

        def test_rejects_duplicate_json_keys(self):
            payload = '{"sha":"ambiguous",' + json.dumps(response)[1:]
            result, body = self.run_reader(payload.encode())
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(body)

        def test_rejects_oversized_api_response(self):
            result, body = self.run_reader(b" " * (1024 * 1024 + 1))
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(body)

        def test_preserves_existing_output(self):
            previous = b"existing evidence must remain unchanged\n"
            result, body = self.run_reader(json.dumps(response).encode(), previous)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(body, previous)

        def test_rejects_incomplete_json(self):
            result, body = self.run_reader(json.dumps(response).encode()[:-1])
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(body)

    return unittest.defaultTestLoader.loadTestsFromTestCase(ReviewedLockReaderTests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reader", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    args = parser.parse_args()
    suite = make_suite(args.reader.resolve(strict=True), args.baseline.read_bytes())
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
