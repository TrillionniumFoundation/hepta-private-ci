"""Observable consistency and exact absence/conditional-independence checks."""

import tempfile
import os
from pathlib import Path
import unittest

import numpy as np

from .conditional_mechanism_v4 import (
    SHAPE_PRIOR, TONE_PRIOR, array_identity, observation_from_factors,
    oracle_text_laws, public_input, source,
)
from .observable_codec_v3 import read_observation, write_observation


class ConditionalMechanismTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_CONDITIONAL_DATA_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = Path(retained) / self._testMethodName if retained else Path(self.temporary.name)
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def test_all_subsets_have_complete_absence_and_only_canonical_visible_values(self):
        observation, _ = source(13, "conditional-v4-qualification")
        for subset in range(1, 16):
            public = public_input(observation, subset)
            self.assertEqual(set(public), {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"})
            for bit, name in enumerate(("image", "audio", "video")):
                mask = public[name + "_mask"]
                if subset & (1 << bit):
                    self.assertGreater(float(mask.sum()), 0.)
                    expected = observation[name].astype(np.float64) / (32767. if name == "audio" else 255.)
                    np.testing.assert_array_equal(public[name], expected * mask)
                else:
                    self.assertEqual(float(np.abs(public[name]).sum() + mask.sum()), 0.)
                self.assertFalse(bool(np.signbit(public[name][mask == 0.]).any()))
            expected_tokens = ([1, 2 + observation["text"][0], 6 + observation["text"][1]]
                               if subset & 8 else [0, 0, 0])
            np.testing.assert_array_equal(public["tokens"], expected_tokens)

    def test_actual_four_files_define_the_same_public_input_and_target(self):
        observation, receipt = source(7, "conditional-v4-qualification")
        restored, hashes = write_observation(observation, self.root / "canonical")
        reread, other = read_observation(self.root / "canonical")
        self.assertEqual(hashes, other)
        self.assertEqual(array_identity(restored), receipt["observation_sha256"])
        for subset in range(1, 16):
            self.assertEqual(array_identity(public_input(observation, subset)),
                             array_identity(public_input(reread, subset)))

    def test_unknown_factor_changes_cannot_leak_into_absent_modalities(self):
        reference = observation_from_factors(0, 0, 7., 8., .03)
        for tone in range(4):
            changed = observation_from_factors(0, tone, 7., 8., .03)
            for subset in (1, 4, 5):
                self.assertEqual(array_identity(public_input(reference, subset)),
                                 array_identity(public_input(changed, subset)))
                self.assertEqual(oracle_text_laws(changed, subset), {"shape": None, "tone": TONE_PRIOR})
        for shape in range(4):
            changed = observation_from_factors(shape, 0, 7., 8., .03)
            self.assertEqual(array_identity(public_input(reference, 2)), array_identity(public_input(changed, 2)))
            self.assertEqual(oracle_text_laws(changed, 2), {"shape": SHAPE_PRIOR, "tone": None})

    def test_instruction_laws_are_exact_without_claiming_other_posteriors(self):
        observation = observation_from_factors(2, 3, 7., 8., .03)
        for subset in range(8, 16):
            self.assertEqual(oracle_text_laws(observation, subset),
                             {"shape": (0., 0., 1., 0.), "tone": (0., 0., 0., 1.)})
        self.assertEqual(oracle_text_laws(observation, 7), {"shape": None, "tone": None})

    def test_roles_replay_and_public_arrays_do_not_alias_private_observation(self):
        first, receipt = source(9, "conditional-v4-train")
        replay, replay_receipt = source(9, "conditional-v4-train")
        dev, _ = source(9, "conditional-v4-dev")
        self.assertEqual(receipt, replay_receipt)
        self.assertEqual(array_identity(first), array_identity(replay))
        self.assertNotEqual(array_identity(first), array_identity(dev))
        public = public_input(first, 15)
        for value in public.values():
            value[:] = 0
        self.assertEqual(array_identity(first), receipt["observation_sha256"])

    def test_invalid_tasks_cannot_be_silently_reinterpreted(self):
        observation, _ = source(1, "conditional-v4-qualification")
        for subset in (0, 16, True, 1.0):
            with self.assertRaises(ValueError):
                public_input(observation, subset)
        for args in ((-1, "train"), (1, ""), (True, "train"), (1, "a" * 161)):
            with self.assertRaises(ValueError):
                source(*args)
        with self.assertRaises(ValueError):
            observation_from_factors(0, 0, 11., 8., .03)


if __name__ == "__main__":
    unittest.main()
