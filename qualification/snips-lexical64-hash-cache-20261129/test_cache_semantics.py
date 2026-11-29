"""Synthetic, non-benchmark cases for cache equality and byte-boundary risks."""
import hashlib
import json
import os
import sys
import unittest
import zlib

from cache_common import BASELINE, ROOT, THREAD_KEYS

if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
    raise RuntimeError("synthetic tests require the frozen single-thread environment")
sys.path.insert(0, str(BASELINE))
import numpy as np
from study_common import features
from cache_features import MappingCache, cached_features


def original_code(prefix, domain, raw):
    domain_bytes = (b"w\0", b"c3\0", b"c4\0")[domain]
    digest = hashlib.sha256(prefix + domain_bytes + raw).digest()
    bucket = int.from_bytes(digest[:8], "big") % (32 if domain == 0 else 31)
    if domain:
        bucket += 32
    return bucket | (64 if digest[8] & 1 else 0)


class CacheSemantics(unittest.TestCase):
    def test_full_key_equality_prevents_crc_collision_hits(self):
        seen, collision = {}, None
        for index in range(8193):
            raw = ("collision-" + str(index)).encode()
            slot = zlib.crc32(b"\0" + raw) & 8191
            if slot in seen:
                collision = (seen[slot], raw)
                break
            seen[slot] = raw
        self.assertIsNotNone(collision)
        left, right = collision
        self.assertNotEqual(left, right)
        prefix = b"fixture-seed\0"
        cache = MappingCache(prefix)
        for raw in (left, right, left):
            self.assertEqual(cache.lookup(0, raw), original_code(prefix, 0, raw))
        counts = cache.report()["counters"]
        self.assertEqual((counts["hits"], counts["misses"], counts["evictions"]), (0, 3, 2))

    def test_64_byte_boundary_and_domain_separation(self):
        prefix = b"fixture-seed\0"
        cache = MappingCache(prefix)
        for raw in (b"a" * 64, b"a" * 64, b"a" * 65, b"a" * 65):
            self.assertEqual(cache.lookup(0, raw), original_code(prefix, 0, raw))
        counts = cache.report()["counters"]
        self.assertEqual((counts["requests"], counts["hits"], counts["misses"], counts["bypasses"]), (4, 1, 1, 2))
        for domain in range(3):
            self.assertEqual(cache.lookup(domain, b"abc"), original_code(prefix, domain, b"abc"))
            self.assertEqual(cache.lookup(domain, b"abc"), original_code(prefix, domain, b"abc"))
        self.assertEqual(cache.report()["counters"]["requests"], 10)

    def test_original_feature_bytes_on_unicode_repetition_and_long_words(self):
        config = json.loads((BASELINE / "PROTOCOL.json").read_bytes())
        texts = [
            "", "same same same", "abc abc abc abc", "café café 🐈 🍕",
            "book a table in 北京", "x" * 64, "x" * 65, "é" * 32, "é" * 33,
            "a_b 12 12 punctuation!!!", "repeated " * 40,
        ]
        rows = [{
            "normalized_text": text, "source_id": "synthetic-" + str(index),
            "normalized_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "label": config["labels"][index % 7], "role": ("fit", "dev", "holdout")[index % 3],
        } for index, text in enumerate(texts)]
        for seed in (config["seed_domain"], "independent-seed"):
            local = dict(config, seed_domain=seed)
            baseline = features(rows, local)
            cached, observation = cached_features(rows, local)
            for left, right in zip(baseline[:4], cached[:4], strict=True):
                self.assertEqual(left.dtype, right.dtype)
                self.assertEqual(left.shape, right.shape)
                self.assertEqual(left.tobytes(), right.tobytes())
            self.assertEqual(baseline[4], cached[4])
            self.assertFalse(cached[0].flags.writeable)
            self.assertTrue(observation["retained_limit_gate"])
            self.assertGreater(observation["counters"]["hits"], 0)
            self.assertGreater(observation["counters"]["bypasses"], 0)

    def test_per_call_cache_is_fresh_and_retained_bound_is_enforced(self):
        config = json.loads((BASELINE / "PROTOCOL.json").read_bytes())
        rows = [{
            "normalized_text": "repeat repeat repeat", "source_id": "synthetic",
            "normalized_sha256": hashlib.sha256(b"repeat repeat repeat").hexdigest(),
            "label": config["labels"][0], "role": "fit",
        }]
        _, first = cached_features(rows, config)
        _, second = cached_features(rows, config)
        self.assertEqual(first, second)
        self.assertGreater(first["counters"]["misses"], 0)
        self.assertLessEqual(first["observed_peak_retained_bytes"], first["proven_maximum_retained_bytes"])
        self.assertLessEqual(first["proven_maximum_retained_bytes"], 1_048_576)
        cache = MappingCache(b"seed\0")
        for index in range(20000):
            raw = (str(index).zfill(64)).encode()
            cache.lookup(0, raw)
        report = cache.report()
        self.assertLessEqual(report["counters"]["occupied"], 8192)
        self.assertGreater(report["counters"]["evictions"], 0)
        self.assertLessEqual(report["observed_peak_retained_bytes"], report["proven_maximum_retained_bytes"])
        self.assertLessEqual(report["proven_maximum_retained_bytes"], 1_048_576)


if __name__ == "__main__":
    unittest.main()
