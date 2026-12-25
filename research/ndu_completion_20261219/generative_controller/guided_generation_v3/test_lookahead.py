"""Target-free exhaustive small-model checks for the neural guidance boundary."""
import itertools
import math
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ascii_mask_decoder"))
sys.path.insert(0, str(ROOT.parent / "constrained_generation_v2"))
sys.path.insert(0, str(ROOT))
from mask_fsa import ConstraintError, TokenBytes
from lookahead import BackwardLookahead, normalized_log_probabilities
from guided_adapter import GuidedMaskTokenProcessor


class GuidedLookaheadTests(unittest.TestCase):
    def setUp(self):
        self.alphabet = "abcd "
        self.k, self.s = len(self.alphabet), len(self.alphabet)+1
        random = np.random.default_rng(71)
        self.log_prob = normalized_log_probabilities(random.normal(size=(self.s**2, self.k)))
        self.prob = np.exp(self.log_prob)
        self.mask = "a_c_"
        self.guide = BackwardLookahead(self.log_prob, self.mask, self.alphabet)
        self.table = TokenBytes({0:b"a",1:b"b",2:b"c",3:b"d",4:b"ab",5:b"cd",6:b"abc",7:b"abcd"})
        self.processor = GuidedMaskTokenProcessor(self.mask,self.table,[8],[91,92],self.guide)

    def brute(self, position, context):
        choices = [[char for char in self.alphabet if char != " "] if known == "_"
                   else [known] for known in self.mask[position:]]
        total = 0.
        for suffix in itertools.product(*choices):
            state, probability = context, 1.
            for char in suffix:
                token = self.alphabet.index(char)
                probability *= self.prob[state, token]
                state = (state % self.s)*self.s+token
            total += probability
        return total

    def test_absolute_h_matches_every_reachable_small_state(self):
        for position, contexts in enumerate(self.guide.contexts):
            for context in contexts:
                exact = math.log(self.brute(position, int(context)))
                self.assertAlmostEqual(self.guide.value(position, int(context)), exact, places=12)

    def test_multichar_candidates_use_their_own_position_and_context(self):
        offered, values, prefix = self.processor.candidate_log_h([91,92])
        self.assertEqual(prefix, b"")
        self.assertEqual(offered, (0,4,6,7))
        for token, observed in zip(offered, values):
            payload = self.table.payloads[token]
            expected = math.log(self.brute(len(payload), self.guide.context(payload)))
            self.assertAlmostEqual(observed, expected, places=12)
        self.assertGreater(max(values)-min(values), .1)
        self.assertEqual(values[-1],0.)

    def test_token_chunking_preserves_exact_same_char_state(self):
        first = self.processor.candidate_log_h([91,92,4])
        second = self.processor.candidate_log_h([91,92,0,1])
        self.assertEqual(first,second)
        self.assertEqual(first[2],b"ab")
        self.assertAlmostEqual(self.guide.after(b"a",b"bc"),self.guide.after(b"ab",b"c"))

    def test_known_prefix_and_position_are_not_ignored(self):
        for prefix in (b"x", b"abx", b"ab c", b"abcdx"):
            with self.subTest(prefix=prefix), self.assertRaises(ConstraintError):
                self.guide.after(prefix,b"")
        with self.assertRaises(ConstraintError):
            self.guide.value(1,self.k*self.s+self.k)

    def test_eos_has_zero_log_bias_only_at_terminal(self):
        offered,values,prefix = self.processor.candidate_log_h([91,92,7])
        self.assertEqual((offered,values,prefix),((8,),(0.,),b"abcd"))
        with self.assertRaises(ConstraintError):
            self.guide.terminal(b"abc")
        with self.assertRaises(ConstraintError):
            self.processor.candidate_log_h([91,92,7,8])

    def test_temperature_multiplier_yields_unit_log_h_coefficient(self):
        _,values,_ = self.processor.candidate_log_h([91,92])
        base=np.array([.2,.3,.4,.5]);h=np.array(values)
        np.testing.assert_allclose((base+.7*h)/.7,base/.7+h,atol=2e-15,rtol=0)

    def test_absolute_scale_survives_different_byte_lengths(self):
        # Uniform rows make same-position vectors constant, but actual h still
        # differs across positions according to the number of unconsumed rules.
        log_prob=np.full((self.s**2,self.k),-math.log(self.k))
        guide=BackwardLookahead(log_prob,self.mask,self.alphabet)
        expected={b"a":(4/5)*(1/5)*(4/5),b"ab":(1/5)*(4/5),
                  b"abc":4/5,b"abcd":1.}
        for prefix,value in expected.items():
            self.assertAlmostEqual(math.exp(guide.after(prefix,b"")),value,places=14)

    def test_invalid_logits_and_mismatched_mask_fail_closed(self):
        bad=self.log_prob.copy();bad[0,0]=np.nan
        with self.assertRaises(ConstraintError):
            BackwardLookahead(bad,self.mask,self.alphabet)
        with self.assertRaises(ConstraintError):
            GuidedMaskTokenProcessor("a_b_",self.table,[8],[91],self.guide)


if __name__ == "__main__":
    unittest.main()
