"""HOST numerical tests. Every supervision/validation key is synthetic."""
from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import numpy as np
import provider as p
import checked_head_edit as c


def latent(first=0., second=0.):
    return [first, second] + [0.] * 30 + [1.]


class CheckedNativeHeadEditTests(unittest.TestCase):
    def setUp(self):
        self.original = p.encode_weights(p.literal_weights())
        self.fit = [dict(episode_id="synthetic-fit", key=latent(1.), head=21, target=1.5)]
        self.keep = [dict(episode_id="synthetic-protection", key=latent())]
        self.held = [dict(episode_id="synthetic-independent-id", key=latent(.75, .25),
                          expected_head=21, candidate_heads=[20, 21, 22, 23],
                          minimum_net_score=1., minimum_margin=.5, protected_heads=[20, 22, 23, 27])]

    def propose(self, **kwargs):
        return c.propose_edit(self.original, self.fit, self.keep, self.held,
                              max_stored_update_norm=kwargs.pop("budget", 2.), **kwargs)

    def test_accepted_exact_native_envelope_and_independent_byte_delta(self):
        snapshot = deepcopy((self.fit, self.keep, self.held))
        selected, report = self.propose()
        self.assertTrue(report["accepted"], report)
        expected = bytearray(self.original)
        # Independent byte construction: only ACT.click coefficient zero changes.
        import struct
        struct.pack_into("<f", expected, 64 + 4 * (3168 + 21 * 32), 1.5)
        self.assertEqual(selected, bytes(expected))
        self.assertEqual(report["stored_update_norm"], 1.5)
        self.assertEqual(snapshot, (self.fit, self.keep, self.held))
        self.assertFalse(report["business_adoption_allowed"])
        self.assertFalse(report["real_episode_provenance_verified"])

    def test_unknown_action_heads_and_recurrent_state_preserved(self):
        selected, report = self.propose()
        self.assertTrue(report["accepted"])
        before, after = p.read_weights_bytes(self.original), p.read_weights_bytes(selected)
        for h in range(28):
            if h != 21:
                self.assertEqual(c.head_bytes(before, h), c.head_bytes(after, h))
        x = np.zeros(32, dtype=np.float32)
        x[[0, 1, 8, 9, 11, 14, 15, 21, 29, 31]] = 1.
        old, new = p.step(before, x, p.initial_state()), p.step(after, x, p.initial_state())
        self.assertEqual(old.state.tobytes(), new.state.tobytes())
        self.assertEqual(old.latent.tobytes(), new.latent.tobytes())
        for h in range(28):
            self.assertEqual(c.score(after, list(new.latent) + [1.], h), float(new.heads[h]))
            if h != 21:
                self.assertEqual(old.heads[h].tobytes(), new.heads[h].tobytes())

    def test_multiple_heads_use_only_their_explicit_supervision(self):
        self.fit.append(dict(episode_id="synthetic-second-fit", key=latent(0., 1.),
                             head=22, target=1.75))
        self.held[0]["protected_heads"] = [20, 23, 27]
        selected, report = self.propose(budget=3.)
        self.assertTrue(report["accepted"], report)
        import struct
        expected = bytearray(self.original)
        struct.pack_into("<f", expected, 64 + 4 * (3168 + 21 * 32), 1.5)
        struct.pack_into("<f", expected, 64 + 4 * (3168 + 22 * 32 + 1), 1.75)
        self.assertEqual(selected, bytes(expected))
        self.assertEqual(report["edited_heads"], [21, 22])
        self.assertFalse(report["unknown_coordinates_used_as_negative_labels"])

    def test_actual_stored_f32_norm_budget_and_exact_boundary(self):
        selected, report = self.propose(budget=1.5)
        self.assertTrue(report["accepted"])
        self.fit[0]["target"] = 1. + .75 * 2. ** -23
        self.held[0]["minimum_net_score"] = .5
        selected, report = self.propose(budget=self.fit[0]["target"])
        self.assertFalse(report["accepted"])
        self.assertEqual(report["rejection_code"], "STORED_UPDATE_NORM_EXCEEDED")
        self.assertGreater(report["stored_update_norm"], self.fit[0]["target"])
        self.assertIs(selected, self.original)

    def test_frozen_heldout_veto_and_no_fit_leakage(self):
        accepted, before = self.propose()
        self.assertTrue(before["accepted"])
        self.held[0]["minimum_net_score"] = 4.
        selected, after = self.propose()
        self.assertFalse(after["accepted"])
        self.assertEqual(after["candidate_sha256"], before["candidate_sha256"])
        self.assertEqual(after["heldout_rows_used_for_fit"], 0)
        self.assertIs(selected, self.original)

    def test_heldout_episode_separation_for_fit_and_protection(self):
        for identity in (self.fit[0]["episode_id"], self.keep[0]["episode_id"]):
            with self.subTest(identity=identity):
                self.held[0]["episode_id"] = identity
                selected, report = self.propose()
                self.assertEqual(report["rejection_code"], "VALIDATION_EPISODE_OVERLAPS_FITTING")
                self.assertIs(selected, self.original)

    def test_infeasible_protection_cannot_modify_parent(self):
        self.keep[0]["key"] = self.fit[0]["key"].copy()
        selected, report = self.propose()
        self.assertFalse(report["accepted"])
        self.assertIs(selected, self.original)

    def test_non_action_supervision_and_invalid_numeric_domains(self):
        for bad in (True, 0, float("nan"), float("inf")):
            with self.subTest(budget=str(bad)):
                selected, report = self.propose(budget=bad)
                self.assertEqual(report["rejection_code"], "POSITIVE_FINITE_STORED_UPDATE_BUDGET")
                self.assertIs(selected, self.original)
        self.fit[0]["head"] = 16
        selected, report = self.propose()
        self.assertEqual(report["rejection_code"], "EXPLICIT_ACTION_HEAD_ONLY")
        self.assertIs(selected, self.original)

    def test_wrong_abi_and_nonstored_key_refused(self):
        with self.assertRaises(ValueError):
            c.propose_edit(bytes(7952), self.fit, self.keep, self.held, max_stored_update_norm=2.)
        self.fit[0]["key"][0] = .1
        selected, report = self.propose()
        self.assertEqual(report["rejection_code"], "KEY_MUST_CONTAIN_STORED_F32_LATENT")
        self.assertIs(selected, self.original)

    def test_zero_model_events_cannot_form_edit_request(self):
        self.fit.clear()
        selected, report = self.propose()
        self.assertEqual(report["rejection_code"], "BOUNDED_EXPLICIT_SUPERVISION_REQUIRED")
        self.assertIs(selected, self.original)

    def test_exact_deployed_edit1_parent_is_native_not_phone_effect_abi(self):
        path = Path(__file__).resolve().parents[1] / "source/assets/hcsn/hcsn-razr-edit1.weights.bin"
        original = path.read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced")
        parent = p.read_weights_bytes(original)
        self.assertEqual(parent["head_weight"].shape, (28, 32))
        # This is synthetic scoring against actual frozen weights, not a phone episode.
        x = latent(1.)
        target = max(c.score(parent, x, h) for h in (20, 21, 22, 23, 27)) + 1.
        fit = [dict(episode_id="synthetic-actual-weight-fit", key=x, head=21, target=target)]
        validation = [dict(episode_id="synthetic-actual-weight-heldout", key=x,
                           expected_head=21, candidate_heads=[20, 21, 22, 23],
                           minimum_net_score=.5, minimum_margin=.5, protected_heads=[20, 22, 23, 27])]
        selected, report = c.propose_edit(original, fit, self.keep, validation, max_stored_update_norm=16.)
        self.assertTrue(report["accepted"], report)
        self.assertEqual(selected[:64 + 4 * 3168], original[:64 + 4 * 3168])
        self.assertFalse(report["device_validated"])
        self.assertFalse(report["real_episode_provenance_verified"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
