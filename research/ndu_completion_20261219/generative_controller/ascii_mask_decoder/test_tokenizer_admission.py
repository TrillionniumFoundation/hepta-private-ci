"""Synthetic decoder-boundary tests; not evidence of actual Qwen admission."""
import copy
import json
import unittest

from mask_fsa import ConstraintError, MaskFSA
from tokenizer_admission import (TokenizerAdmission, byte_alphabet, contract_digest, inspect_bytelevel_definition,
                                  verify_decode_observations)

EOS = 400


def definition():
    alphabet = byte_alphabet()
    vocab = {char: byte for byte, char in enumerate(alphabet)}
    vocab.update({"ab": 300, "a"+alphabet[32]+"b": 301, "\u2603": 302, "": 303, "a"*64: 304})
    return {"decoder": {"type": "ByteLevel"}, "normalizer": None,
            "model": {"type": "BPE", "vocab": vocab},
            "added_tokens": [{"id": EOS, "content": "<eos>", "special": True},
                             {"id": 300, "content": "ab", "special": False}]}


class SyntheticByteLevel:
    def __init__(self, config):
        self.config = config
        self.all_special_ids = [EOS]
        self.backend_tokenizer = self
        self.mutate = None

    def to_str(self):
        return json.dumps(self.config)

    def decode(self, ids, skip_special_tokens=False, clean_up_tokenization_spaces=False):
        tokens = {value: key for key, value in self.config["model"]["vocab"].items()}
        tokens.update({row["id"]: row["content"] for row in self.config["added_tokens"]})
        inverse = {char: byte for byte, char in enumerate(byte_alphabet())}
        raw = b""
        for token_id in ids:
            if skip_special_tokens and token_id in self.all_special_ids:
                continue
            token = tokens[token_id]
            raw += (bytes(inverse[char] for char in token) if all(char in inverse for char in token)
                    else token.encode("utf-8"))
        text = raw.decode("utf-8", errors="replace")
        return self.mutate(ids, text) if self.mutate else text

    def batch_decode(self, sequences, **kwargs):
        return [self.decode(ids, **kwargs) for ids in sequences]


class TokenizerAdmissionTests(unittest.TestCase):
    def test_byte_alphabet_is_a_bijection_for_all_bytes(self):
        alphabet = byte_alphabet()
        self.assertEqual(len(set(alphabet)), 256)
        inverse = {char: byte for byte, char in enumerate(alphabet)}
        self.assertEqual(bytes(inverse[char] for char in alphabet), bytes(range(256)))

    def test_non_ascii_empty_long_unmapped_and_added_tokens_never_enter_table(self):
        table, inspection = inspect_bytelevel_definition(definition(), [EOS], [EOS])
        expected = {byte: bytes([byte]) for byte in range(32, 127) if byte != 95}
        expected[301] = b"a b"
        self.assertEqual(dict(table.payloads), expected)
        self.assertEqual(inspection["one_byte_coverage_count"], 94)
        self.assertEqual(inspection["admitted_ascii_tokens"], 95)

    def test_utf8_fragment_composition_counterexample_is_excluded(self):
        config = definition()
        tokenizer = SyntheticByteLevel(config)
        self.assertNotEqual(tokenizer.decode([195])+tokenizer.decode([169]), tokenizer.decode([195, 169]))
        self.assertEqual(tokenizer.decode([195, 169]), "\u00e9")
        table, _ = inspect_bytelevel_definition(config, [EOS], [EOS])
        self.assertTrue({195, 169}.isdisjoint(table.payloads))

    def test_decoder_chains_normalizers_and_missing_byte_coverage_fail(self):
        for mutate in [lambda x: x.update(decoder={"type": "Sequence", "decoders": [{"type": "ByteLevel"}]}),
                       lambda x: x.update(decoder={"type": "ByteLevel", "cleanup": True}),
                       lambda x: x.update(normalizer={"type": "NFKC"}),
                       lambda x: x["model"].update(type="Unigram"),
                       lambda x: x["model"]["vocab"].pop(byte_alphabet()[32]),
                       lambda x: x["model"]["vocab"].pop("~")]:
            config = definition()
            mutate(config)
            with self.assertRaises(ConstraintError):
                inspect_bytelevel_definition(config, [EOS], [EOS])

    def test_eos_and_duplicate_vocabulary_identity_are_checked(self):
        for special, eos in [([], [EOS]), ([EOS], [33]), ([EOS], []), ([EOS], [EOS, EOS]), ([True], [EOS])]:
            with self.subTest(special=special, eos=eos), self.assertRaises(ConstraintError):
                inspect_bytelevel_definition(definition(), special, eos)
        config = definition()
        config["model"]["vocab"]["duplicate"] = ord("a")
        with self.assertRaises(ConstraintError):
            inspect_bytelevel_definition(config, [EOS], [EOS])

    def test_live_observation_contract_catches_single_and_contextual_mismatch(self):
        config = definition()
        table, _ = inspect_bytelevel_definition(config, [EOS], [EOS])
        tokenizer = SyntheticByteLevel(config)
        result = verify_decode_observations(tokenizer, table, [EOS])
        self.assertEqual(result, {"single_token_checks": 95, "all_token_concatenation_groups": 1,
                                  "one_byte_ordered_pair_checks": 8836, "terminal_eos_checks": 1})
        for mutate in [lambda ids, text: "bad" if ids == [97] else text,
                       lambda ids, text: text+" " if len(ids) > 1 else text,
                       lambda ids, text: "not-empty" if ids == [EOS] else text]:
            tokenizer.mutate = mutate
            with self.assertRaises(ConstraintError):
                verify_decode_observations(tokenizer, table, [EOS])

    def test_completion_rechecks_object_configuration_and_raw_quotes(self):
        config = definition()
        table, inspection = inspect_bytelevel_definition(config, [EOS], [EOS])
        tokenizer = SyntheticByteLevel(config)
        admission = TokenizerAdmission(table, (EOS,), {"definition": inspection}, tokenizer)
        machine = MaskFSA("'_ _'", table, [EOS])
        ids = [39, 97, 32, 98, 39, EOS]
        self.assertEqual(admission.complete(tokenizer, machine, ids), "'a b'")
        tokenizer.mutate = lambda ids, text: text.strip("'")
        with self.assertRaises(ConstraintError):
            admission.complete(tokenizer, machine, ids)
        tokenizer.mutate = None
        with self.assertRaises(ConstraintError):
            admission.verify_binding(SyntheticByteLevel(copy.deepcopy(config)))
        config["decoder"] = {"type": "Replace", "pattern": "a", "content": "b"}
        admission.receipt["definition"]["contract_sha256"] = contract_digest(config, [EOS])
        with self.assertRaises(ConstraintError):
            admission.verify_binding(tokenizer)


if __name__ == "__main__":
    unittest.main()
