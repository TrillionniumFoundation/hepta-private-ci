"""Finite language and adversarial-boundary checks; no tokenizer or model needed."""
from itertools import product
import unittest

from mask_fsa import ConstraintError, Cursor, MaskFSA, TokenBytes, current_caption_mask

EOS = 999


class MaskFSATests(unittest.TestCase):
    def test_token_may_cross_known_hole_and_space_positions(self):
        machine = MaskFSA("a_ _", TokenBytes({0: b"ab c", 1: b"abx", 2: b"ab cd"}), [EOS])
        self.assertEqual(machine.allowed_token_ids([]), (0,))
        self.assertEqual(machine.allowed_token_ids([0]), (EOS,))
        self.assertEqual(machine.complete([0, EOS]), "ab c")

    def test_each_hole_admits_only_printable_nonspace_nonunderscore(self):
        tokens = TokenBytes({byte: bytes([byte]) for byte in range(32, 127)})
        machine = MaskFSA("_", tokens, [EOS])
        expected = tuple(byte for byte in range(33, 127) if byte != 95)
        self.assertEqual(machine.allowed_token_ids([]), expected)
        for byte in expected:
            self.assertEqual(machine.complete([byte, EOS]), chr(byte))
        for byte in (32, 95):
            with self.subTest(byte=byte), self.assertRaises(ConstraintError):
                machine.complete([byte, EOS])

    def test_known_spaces_and_quotes_are_preserved_without_cleanup(self):
        machine = MaskFSA("'_ _'", TokenBytes({0: b"'a b'", 1: b"a b", 2: b"'a_b'"}), [EOS])
        self.assertEqual(machine.allowed_token_ids([]), (0,))
        self.assertEqual(machine.complete([0, EOS]), "'a b'")

    def test_dead_end_tokens_are_removed_before_dispatch(self):
        machine = MaskFSA("____", TokenBytes({0: b"abc", 1: b"ab"}), [EOS])
        self.assertEqual(machine.allowed_token_ids([]), (1,))
        self.assertEqual(machine.allowed_token_ids([1]), (1,))
        self.assertEqual(machine.complete([1, 1, EOS]), "abab")
        with self.assertRaises(ConstraintError):
            machine.advance(Cursor(), 0)
        with self.assertRaises(ConstraintError):
            MaskFSA("___", TokenBytes({1: b"ab"}), [EOS])

    def test_eos_must_be_last_and_only_after_complete_length(self):
        machine = MaskFSA("a", TokenBytes({0: b"a"}), [EOS, EOS+1])
        self.assertEqual(machine.allowed_token_ids([0]), (EOS, EOS+1))
        for history in ([], [EOS], [0], [0, EOS, EOS], [0, EOS, 0]):
            with self.subTest(history=history), self.assertRaises(ConstraintError):
                machine.complete(history)
        self.assertEqual(machine.complete([0, EOS+1]), "a")
        with self.assertRaises(ConstraintError):
            machine.allowed_token_ids([0, EOS])

    def test_invalid_or_zero_progress_token_bytes_are_rejected(self):
        for payload in (b"", b"\n", b"\xc3", b"\xc3\xa9", b"a"*64):
            with self.subTest(payload=payload), self.assertRaises(ConstraintError):
                TokenBytes({0: payload})
        for token_id in (-1, True, "0"):
            with self.subTest(token_id=token_id), self.assertRaises(ConstraintError):
                TokenBytes({token_id: b"a"})
        for eos in ([], [0], [EOS, EOS], [True]):
            with self.subTest(eos=eos), self.assertRaises(ConstraintError):
                MaskFSA("a", TokenBytes({0: b"a"}), eos)

    def test_longest_single_byte_path_uses_exactly_64_tokens(self):
        machine = MaskFSA("_"*63, TokenBytes({0: b"a"}), [EOS])
        history = []
        for _ in range(63):
            self.assertEqual(machine.allowed_token_ids(history), (0,))
            history.append(0)
        self.assertEqual(machine.allowed_token_ids(history), (EOS,))
        history.append(EOS)
        self.assertEqual(machine.maximum_new_tokens, 64)
        self.assertEqual(machine.complete(history), "a"*63)
        with self.assertRaises(ConstraintError):
            machine.complete(history+[0])

    def test_empty_language_word_requires_one_terminal_eos(self):
        machine = MaskFSA("", TokenBytes({0: b"a"}), [EOS])
        self.assertEqual((machine.maximum_new_tokens, machine.allowed_token_ids([])), (1, (EOS,)))
        self.assertEqual(machine.complete([EOS]), "")

    def test_finite_language_equals_independent_character_enumeration(self):
        tokens = TokenBytes({0: b"a", 1: b"b", 2: b" ", 3: b"ab", 4: b"ba"})
        for mask in ("__", "a_", "_ ", "a a", "_ _", "____"):
            machine = MaskFSA(mask, tokens, [EOS])
            expected = {"".join(chars) for chars in product("ab ", repeat=len(mask))
                        if all(char in "ab" if mark == "_" else char == mark
                               for char, mark in zip(chars, mask))}
            actual, pending = set(), [()]
            while pending:
                history = pending.pop()
                for token in machine.allowed_token_ids(history):
                    successor = (*history, token)
                    self.assertLessEqual(len(successor), len(mask)+1)
                    if token == EOS:
                        actual.add(machine.complete(successor))
                    else:
                        pending.append(successor)
            self.assertEqual(actual, expected)

    def test_input_table_mutation_cannot_change_compiled_transitions(self):
        source = {0: b"a"}
        table = TokenBytes(source)
        machine = MaskFSA("a", table, [EOS])
        source[0] = b"b"
        self.assertEqual(machine.complete([0, EOS]), "a")
        with self.assertRaises(TypeError):
            table.payloads[0] = b"b"

    def test_current_cohort_damage_convention_is_checked_separately(self):
        self.assertEqual(current_caption_mask("c_o_e c_p_o_r_"), b"c_o_e c_p_o_r_")
        for mask in ("a_", "_b_d", "abcd", " a__", "a__ ", "a\tb_", "a_\u00e9_", "a_"*32):
            with self.subTest(mask=mask), self.assertRaises(ConstraintError):
                current_caption_mask(mask)


if __name__ == "__main__":
    unittest.main()
