"""Synthetic selector/custody controls, with no source audio or model access."""
import hashlib
import tempfile
from pathlib import Path
import unittest
import urllib.request

from acquire_source import HTTPSRedirects
from preparation_io import publish, read_bound
from selection import CONTENT_KEYS, select


def fixture(n=8):
    return [{"id": "fixture-%02d" % i, **{k: hashlib.sha256((str(i) + k).encode()).hexdigest()
             for k in (*CONTENT_KEYS, "length_plus_prefix_sha256")}} for i in range(n)]


class PreparationTests(unittest.TestCase):
    def test_transitive_component_and_exposure(self):
        rows = fixture()
        rows[1][CONTENT_KEYS[0]] = rows[0][CONTENT_KEYS[0]]
        rows[2][CONTENT_KEYS[-1]] = rows[1][CONTENT_KEYS[-1]]
        indices, summary = select(rows, {rows[0]["length_plus_prefix_sha256"]}, set(), "ns:", "rev", 5)
        self.assertEqual({rows[i]["id"] for i in indices}, {"fixture-%02d" % i for i in range(3, 8)})
        self.assertEqual((summary["content_components"], summary["excluded_components"], summary["duplicate_aliases"]), (6, 1, 2))

    def test_stable_order_and_known_id_exclusion(self):
        rows = fixture()
        _, a = select(rows, set(), {"fixture-04"}, "ns:", "rev", 6)
        _, b = select(list(reversed(rows)), set(), {"fixture-04"}, "ns:", "rev", 6)
        self.assertEqual(a["selected_ids"], b["selected_ids"])
        self.assertNotIn("fixture-04", a["selected_ids"])

    def test_insufficient_pool_and_duplicate_id_fail(self):
        with self.assertRaises(ValueError):
            select(fixture(3), set(), set(), "ns:", "rev", 4)
        rows = fixture(3); rows[1]["id"] = rows[0]["id"]
        with self.assertRaises(ValueError):
            select(rows, set(), set(), "ns:", "rev", 1)

    def test_create_only_and_full_hash(self):
        with tempfile.TemporaryDirectory(prefix="stage-e-qualification-", dir="/tmp") as name:
            path = Path(name) / "fixture.bin"
            pin = publish(path, b"public synthetic fixture")
            self.assertEqual(read_bound(path, pin), b"public synthetic fixture")
            with self.assertRaises(FileExistsError):
                publish(path, b"public synthetic fixture")
            with self.assertRaises(ValueError):
                read_bound(path, {**pin, "sha256": "0" * 64})

    def test_redirect_scope(self):
        handler = HTTPSRedirects()
        request = urllib.request.Request("https://huggingface.co/datasets/fixture")
        for url in ("http://huggingface.co/a", "https://evil.invalid/a", "https://user@hf.co/a"):
            with self.assertRaises(ValueError):
                handler.redirect_request(request, None, 302, "Found", {}, url)
        for _ in range(4):
            handler.redirect_request(request, None, 302, "Found", {}, "https://cdn.hf.co/a")
        with self.assertRaises(ValueError):
            handler.redirect_request(request, None, 302, "Found", {}, "https://cdn.hf.co/a")


if __name__ == "__main__":
    unittest.main()
