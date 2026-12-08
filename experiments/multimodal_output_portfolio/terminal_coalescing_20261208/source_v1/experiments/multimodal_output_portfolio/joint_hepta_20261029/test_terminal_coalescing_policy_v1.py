"""Policy-law boundary checks; no model, codec, optimizer or formal sample."""

import unittest

import torch

from .terminal_coalescing_policy_v1 import (
    STOP,
    VERIFY,
    action_log_probability,
    choose,
    dominated,
    policy_laws,
)
from .terminal_coalescing_runtime_v1 import make_terminal_profile


class TerminalPolicyTests(unittest.TestCase):
    def test_gate_boundaries(self):
        cases = (
            (84, 0, 3, False, False, False),
            (85, 0, 3, False, False, True),
            (109, 0, 3, False, False, True),
            (110, 0, 3, False, False, False),
            (180, 0, 1, False, False, True),
            (180, 1, 1, False, False, False),
            (105, 0, 3, True, False, False),
            (105, 0, 3, False, True, False),
            (105, 1, 2, False, False, True),
            (105, 0, 0, False, False, False),
        )
        for remaining, steps, horizon, fresh, stopped, expected in cases:
            self.assertIs(
                dominated(
                    remaining=remaining,
                    steps=steps,
                    horizon=horizon,
                    fresh=fresh,
                    stopped=stopped,
                ),
                expected,
            )
        with self.assertRaises(ValueError):
            dominated(remaining=True, steps=0, horizon=3, fresh=False)

    def test_probability_pushforward_no_renormalization(self):
        logits = torch.tensor(
            [[0.2, -0.1, 0.3, -0.4, 0.5, 0.6, -0.7]], dtype=torch.float64
        )
        legal = torch.ones_like(logits, dtype=torch.bool)
        original = policy_laws(logits, legal, coalesce=False)
        self.assertTrue(
            torch.equal(
                original.latent_log_probabilities, original.effective_log_probabilities
            )
        )
        law = policy_laws(logits, legal, coalesce=True)
        old, new = (
            law.latent_log_probabilities.exp(),
            law.effective_log_probabilities.exp(),
        )
        self.assertTrue(
            torch.equal(
                law.latent_log_probabilities[:, :VERIFY],
                law.effective_log_probabilities[:, :VERIFY],
            )
        )
        self.assertEqual(float(new[0, VERIFY]), 0.0)
        self.assertAlmostEqual(
            float(new[0, STOP]), float(old[0, STOP] + old[0, VERIFY]), places=15
        )
        self.assertAlmostEqual(float(new.sum()), 1.0, places=15)
        wrong = logits.masked_fill(~law.effective_legal_mask, -torch.inf).softmax(-1)
        self.assertGreater(float((wrong - new).abs().max()), 1e-3)

    def test_owned_policy_rng_matches_latent_draw(self):
        logits = torch.tensor(
            [[0.2, -0.1, 0.3, -0.4, 0.5, 0.6, -0.7]], dtype=torch.float64
        )
        law = policy_laws(
            logits, torch.ones_like(logits, dtype=torch.bool), coalesce=True
        )
        for seed in range(16):
            old_rng = torch.Generator().manual_seed(seed)
            new_rng = torch.Generator().manual_seed(seed)
            old = int(
                torch.multinomial(
                    law.latent_log_probabilities.exp(), 1, generator=old_rng
                ).item()
            )
            actual = choose(law, strategy="dynamic", generator=new_rng)
            self.assertEqual(actual.latent_index, old)
            self.assertEqual(actual.effective_index, STOP if old == VERIFY else old)
            self.assertTrue(torch.equal(old_rng.get_state(), new_rng.get_state()))

    def test_greedy_maps_old_argmax(self):
        probabilities = torch.tensor(
            [[0.4, 0.01, 0.01, 0.01, 0.01, 0.3, 0.26]], dtype=torch.float64
        )
        law = policy_laws(
            probabilities.log(),
            torch.ones_like(probabilities, dtype=torch.bool),
            coalesce=True,
        )
        rng = torch.Generator().manual_seed(31)
        before = rng.get_state().clone()
        actual = choose(law, strategy="greedy", generator=rng)
        self.assertEqual(actual.latent_index, 0)
        self.assertEqual(actual.effective_index, 0)
        self.assertEqual(int(law.effective_log_probabilities.argmax(-1).item()), STOP)
        self.assertTrue(torch.equal(before, rng.get_state()))

    def test_score_representations_are_distinct(self):
        logits = torch.tensor(
            [[0.2, -0.1, 0.3, -0.4, 0.5, 0.6, -0.7]],
            dtype=torch.float64,
            requires_grad=True,
        )
        law = policy_laws(
            logits, torch.ones_like(logits, dtype=torch.bool), coalesce=True
        )
        effective = action_log_probability(law, STOP, representation="effective")
        reference = torch.logsumexp(
            law.latent_log_probabilities[0, VERIFY : STOP + 1], 0
        )
        self.assertTrue(torch.equal(effective, reference))
        right = torch.autograd.grad(effective, logits, retain_graph=True)[0]
        wrong = torch.autograd.grad(
            action_log_probability(law, STOP, representation="latent"), logits
        )[0]
        self.assertGreater(float((right - wrong).abs().max()), 0.1)
        with self.assertRaises(ValueError):
            action_log_probability(law, VERIFY, representation="effective")

    def test_invalid_support_rejected(self):
        self.assertEqual(
            make_terminal_profile(3)["resource_observation"], "logical_zero"
        )
        with self.assertRaises(ValueError):
            make_terminal_profile(3, resource_observation="measured")
        logits = torch.zeros((1, 7), dtype=torch.float64)
        legal = torch.ones_like(logits, dtype=torch.bool)
        legal[0, VERIFY] = False
        with self.assertRaises(ValueError):
            policy_laws(logits, legal, coalesce=True)
        legal[0, STOP] = False
        with self.assertRaises(ValueError):
            policy_laws(logits, legal, coalesce=False)
        with self.assertRaises(ValueError):
            policy_laws(logits.float(), torch.ones_like(legal), coalesce=True)


if __name__ == "__main__":
    unittest.main()
