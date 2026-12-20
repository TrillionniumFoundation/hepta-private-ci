"""Narrow NFC checks; synthetic objects are not actual Qwen admission."""
import copy
import unittest
import unicodedata

from mask_fsa import ConstraintError
from test_tokenizer_admission import EOS, SyntheticByteLevel, definition
from tokenizer_admission import inspect_bytelevel_definition, verify_ascii_normalizer


class SyntheticNFC:
    def __init__(self, corrupt=None):
        self.corrupt = corrupt

    def normalize_str(self, text):
        return "changed" if text == self.corrupt else unicodedata.normalize("NFC", text)


class NFCAdmissionTests(unittest.TestCase):
    def tokenizer(self, corrupt=None):
        config = definition()
        config["normalizer"] = {"type": "NFC"}
        tokenizer = SyntheticByteLevel(config)
        tokenizer.normalizer = SyntheticNFC(corrupt)
        return tokenizer

    def test_exact_nfc_preserves_table_and_changes_bound_contract(self):
        original = definition()
        changed = copy.deepcopy(original)
        changed["normalizer"] = {"type": "NFC"}
        identity_table, identity_report = inspect_bytelevel_definition(original, [EOS], [EOS])
        nfc_table, nfc_report = inspect_bytelevel_definition(changed, [EOS], [EOS])
        self.assertEqual(dict(identity_table.payloads), dict(nfc_table.payloads))
        self.assertNotEqual(identity_report["contract_sha256"], nfc_report["contract_sha256"])
        self.assertEqual(nfc_report["normalizer"], {"type": "NFC"})

    def test_unsupported_normalizers_and_non_bpe_remain_rejected(self):
        for normalizer in ({"type": "NFKC"}, {"type": "NFD"}, {"type": "NFC", "extra": False},
                           {"type": "Sequence", "normalizers": [{"type": "NFC"}]}, {}, "NFC"):
            config = definition()
            config["normalizer"] = normalizer
            with self.subTest(normalizer=normalizer), self.assertRaises(ConstraintError):
                inspect_bytelevel_definition(config, [EOS], [EOS])
        config = self.tokenizer().config
        config["model"]["type"] = "Unigram"
        with self.assertRaises(ConstraintError):
            inspect_bytelevel_definition(config, [EOS], [EOS])

    def test_ascii_fixed_point_observations_have_explicit_limited_domain(self):
        self.assertEqual(verify_ascii_normalizer(self.tokenizer()), {
            "configuration": {"type": "NFC"}, "domain": "U+0000..U+007F",
            "empty_string_checks": 1, "ascii_singleton_checks": 128,
            "ascii_ordered_pair_checks": 16384, "bounded_ascii_sequence_checks": 4,
            "maximum_observed_sequence_length": 128, "general_unicode_concatenation_claim": False})
        self.assertNotEqual(unicodedata.normalize("NFC", "a")+unicodedata.normalize("NFC", "\u0302"),
                            unicodedata.normalize("NFC", "a\u0302"))

    def test_backend_changes_at_empty_single_pair_or_long_string_fail(self):
        for text in ("", "a", "\x00", "a_", "\x00\x7f", "a"*63):
            with self.subTest(text=repr(text)), self.assertRaises(ConstraintError):
                verify_ascii_normalizer(self.tokenizer(text))

    def test_identity_fixture_is_not_a_production_nfc_observation(self):
        tokenizer = self.tokenizer()
        tokenizer.config["normalizer"] = None
        with self.assertRaises(ConstraintError):
            verify_ascii_normalizer(tokenizer)
        tokenizer.config["normalizer"] = {"type": "NFC"}
        tokenizer.normalizer = None
        with self.assertRaises(ConstraintError):
            verify_ascii_normalizer(tokenizer)


if __name__ == "__main__":
    unittest.main()
