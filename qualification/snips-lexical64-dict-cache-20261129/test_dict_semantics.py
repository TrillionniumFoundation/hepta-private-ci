"""Synthetic equality checks only; no public corpus, model, or timing trial."""
import hashlib
import json
import os
import sys
import unittest
from unittest.mock import patch

from dict_common import BASELINE, THREAD_KEYS

if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
    raise RuntimeError("synthetic tests require the frozen single-thread environment")
sys.path.insert(0, str(BASELINE))
from study_common import features
from dict_cache_features import dict_cached_features


def rows_for(texts, config):
    return [{
        "normalized_text": text, "source_id": "synthetic-" + str(index),
        "normalized_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "label": config["labels"][index % 7],
        "role": ("fit", "dev", "holdout")[index % 3],
    } for index, text in enumerate(texts)]


class DictCacheSemantics(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((BASELINE / "PROTOCOL.json").read_bytes())

    def assert_equal_arrays(self, original, candidate):
        for left, right in zip(original[:4], candidate[:4], strict=True):
            self.assertEqual(left.dtype, right.dtype)
            self.assertEqual(left.shape, right.shape)
            self.assertEqual(left.tobytes(), right.tobytes())
        self.assertEqual(original[4], candidate[4])
        self.assertFalse(candidate[0].flags.writeable)

    def assert_memory_bound(self, observation):
        self.assertLessEqual(observation["final_entries"], 4096)
        self.assertLessEqual(observation["observed_max_dict_container_bytes"], 262144)
        self.assertLessEqual(
            observation["observed_conservative_peak_retained_bytes"],
            observation["structural_maximum_retained_bytes"],
        )
        self.assertLessEqual(observation["structural_maximum_retained_bytes"], 1048576)

    def test_unicode_and_utf8_boundaries_equal_original_for_two_seeds(self):
        texts = [
            "", "same same same", "abc abc abc abc", "café café 🐈 🍕",
            "book a table in 北京", "x" * 64, "x" * 65, "é" * 32, "é" * 33,
            "a_b 12 12 punctuation!!!", "repeated " * 40,
        ]
        for seed in (self.config["seed_domain"], "independent-seed"):
            config = dict(self.config, seed_domain=seed)
            rows = rows_for(texts, config)
            original = features(rows, config)
            candidate, observation = dict_cached_features(rows, config)
            self.assert_equal_arrays(original, candidate)
            self.assert_memory_bound(observation)
            self.assertGreater(observation["long_token_bypasses"], 0)

    def test_full_generation_clear_preserves_original_feature_bytes(self):
        rows = rows_for([" ".join("word" + str(index).zfill(5) for index in range(4201))], self.config)
        original = features(rows, self.config)
        candidate, observation = dict_cached_features(rows, self.config)
        self.assert_equal_arrays(original, candidate)
        self.assert_memory_bound(observation)
        self.assertGreaterEqual(observation["full_table_clears"], 1)
        self.assertGreaterEqual(observation["eligible_mapping_misses_derived_from_insertions"], 4201)

    def test_zero_code_uses_hit_path(self):
        prefix = self.config["seed_domain"].encode() + b"\0"
        word = None
        for index in range(10000):
            raw = ("zerocode" + str(index)).encode()
            digest = hashlib.sha256(prefix + b"w\0" + raw).digest()
            if int.from_bytes(digest[:8], "big") % 32 == 0 and digest[8] & 1 == 0:
                word = raw
                break
        self.assertIsNotNone(word, "fixed synthetic search failed to find packed code zero")
        rows = rows_for([" ".join([word.decode()] * 3)], self.config)
        original = features(rows, self.config)
        original_sha, calls = hashlib.sha256, []
        target = prefix + b"w\0" + word

        def counted(value=b"", *args, **kwargs):
            if value == target:
                calls.append(value)
            return original_sha(value, *args, **kwargs)

        with patch.object(hashlib, "sha256", side_effect=counted):
            candidate, observation = dict_cached_features(rows, self.config)
        self.assert_equal_arrays(original, candidate)
        self.assert_memory_bound(observation)
        self.assertEqual(len(calls), 1)

    def test_each_invocation_recomputes_its_first_mapping(self):
        rows = rows_for(["repeat repeat repeat"], self.config)
        original = features(rows, self.config)
        original_sha, calls = hashlib.sha256, []
        target = self.config["seed_domain"].encode() + b"\0w\0repeat"

        def counted(value=b"", *args, **kwargs):
            if value == target:
                calls.append(value)
            return original_sha(value, *args, **kwargs)

        with patch.object(hashlib, "sha256", side_effect=counted):
            first, first_observation = dict_cached_features(rows, self.config)
            self.assertEqual(len(calls), 1)
            second, second_observation = dict_cached_features(rows, self.config)
            self.assertEqual(len(calls), 2)
        self.assert_equal_arrays(original, first)
        self.assert_equal_arrays(original, second)
        self.assertEqual(first_observation, second_observation)
        self.assert_memory_bound(first_observation)


if __name__ == "__main__":
    unittest.main()
