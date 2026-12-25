"""Reject any broadened normalizer/decoder contract without loading a model."""
import copy
from pathlib import Path
import sys
import unittest
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parent.parent / "ascii_mask_decoder"))
from mask_fsa import ConstraintError
from tokenizer_admission import byte_alphabet, contract_digest, inspect_bytelevel_definition, PRINTABLE


class NormalizerAdmissionTests(unittest.TestCase):
    def setUp(self):
        alphabet = byte_alphabet()
        self.definition = {
            "normalizer": {"type": "NFC"},
            "decoder": {"type": "ByteLevel", "add_prefix_space": True,
                        "trim_offsets": True, "use_regex": True},
            "model": {"type": "BPE", "vocab": {alphabet[value]: value for value in PRINTABLE}},
            "added_tokens": [{"id": 1000, "special": True, "content": "<eos>"}],
        }

    def test_precise_nfc_contract_and_complete_ascii_coverage(self):
        table, receipt = inspect_bytelevel_definition(self.definition, [1000], [1000])
        self.assertEqual(len(table.payloads), 94)
        self.assertEqual(receipt["input_normalizer"], {"type": "NFC"})
        self.assertEqual(receipt["one_byte_coverage_count"], 94)

    def test_other_normalizers_and_extra_options_rejected(self):
        for normalizer in (None, {"type": "NFD"}, {"type": "NFKC"},
                           {"type": "Sequence", "normalizers": [{"type": "NFC"}]},
                           {"type": "NFC", "extra": False}):
            candidate = copy.deepcopy(self.definition)
            candidate["normalizer"] = normalizer
            with self.subTest(normalizer=normalizer), self.assertRaises(ConstraintError):
                inspect_bytelevel_definition(candidate, [1000], [1000])

    def test_decoder_composition_is_not_silently_accepted(self):
        candidate = copy.deepcopy(self.definition)
        candidate["decoder"] = {"type": "Sequence", "decoders": [candidate["decoder"]]}
        with self.assertRaises(ConstraintError):
            inspect_bytelevel_definition(candidate, [1000], [1000])

    def test_normalizer_remains_in_mutation_binding(self):
        before = contract_digest(self.definition, [1000])
        self.definition["normalizer"] = None
        self.assertNotEqual(before, contract_digest(self.definition, [1000]))

    def test_ascii_prompt_alphabet_is_nfc_fixed(self):
        raw = "".join(chr(value) for value in range(128))
        self.assertEqual(unicodedata.normalize("NFC", raw), raw)


if __name__ == "__main__":
    unittest.main()
