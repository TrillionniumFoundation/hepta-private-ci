"""Focused admission/state invariants, without pretending to execute HIA."""
from dataclasses import replace
from fractions import Fraction as F
import io
import json
from pathlib import Path
import unittest
import warnings
import zipfile

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank
from ..numeric_belief_20261231.model import Belief
from .binding import BoundNumericBank, NativeBankState, Q30, canonical, decode_state, digest, encode_state

RUNTIME = "0"*64
FROZEN_SHA = "377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278"


def archive(model):
    return model.dumps()


class BindingTests(unittest.TestCase):
    def test_exact_frozen_896_words_and_nonuniform_joint_prior(self):
        raw = (Path(__file__).resolve().parents[3]/"evidence/dyadic-spike-frozen/dyadic_static_spike.npz").read_bytes()
        self.assertEqual(digest(raw), FROZEN_SHA)
        bound = BoundNumericBank(raw, RUNTIME)
        self.assertEqual(bound.k, 64)
        self.assertEqual(bound.admission["f32_parameter_count"], 896)
        self.assertEqual(bound.admission["initial_mass_deficit_units"], 32)
        self.assertEqual(bound.admission["zeroed_positive_prior_indices"], [])
        expected = [Q30//(32 if index//2 % 8 == 0 else 224) for index in range(128)]
        self.assertEqual(bound.admission["prior_q30_words"], expected)
        self.assertEqual(bound.admission["probability_q16"], [(17+2*j)*2048 for j in range(8) for _ in range(8)])
        self.assertEqual(bound.admission["hazard_q16"], [i*4096 for _ in range(8) for i in range(8)])
        self.assertEqual(bound.restore(bound.checkpoint(bound.initial())), bound.initial())

    def test_every_arbitrary_joint_prior_word_changes_explicit_genesis(self):
        bank, _ = compile_bank((.625, .875), (.125,))
        prior = np.array([[1, 3], [5, 7]], dtype="<f4")
        model = Belief(prior, bank.transition, bank.emission, bank.readout)
        bound = BoundNumericBank(archive(model), RUNTIME)
        self.assertEqual(bound.admission["normalized_prior_fractions"], [str(F(value, 16)) for value in (1, 3, 5, 7)])
        self.assertEqual(bound.genesis, encode_state([Q30//16, 5*Q30//16], [3*Q30//16, 7*Q30//16]))
        extreme = prior.copy()
        extreme[:] = np.nextafter(np.float32(0), np.float32(1))
        extreme[0, 0] = np.finfo(np.float32).max
        extreme_model = Belief(extreme, bank.transition, bank.emission, bank.readout)
        extreme_bound = BoundNumericBank(archive(extreme_model), RUNTIME)
        self.assertEqual(extreme_bound.admission["zeroed_positive_prior_indices"], [1, 2, 3])
        self.assertEqual(extreme_bound.admission["initial_mass_deficit_units"], 1)

    def test_rejects_noncanonical_or_unrepresentable_words(self):
        bank, _ = compile_bank((.75,), (.125,))
        altered = []
        readout = bank.readout.copy()
        readout[0, 0] = .5
        altered.append(Belief(bank.prior, bank.transition, bank.emission, readout))
        asymmetric = np.array([[[.75, .125], [.25, .875]]], dtype="<f4")
        altered.append(Belief(bank.prior, asymmetric, bank.emission, bank.readout))
        h = 1/(1 << 17)
        transition = np.array([[[1-h, h], [h, 1-h]]], dtype="<f4")
        altered.append(Belief(bank.prior, transition, bank.emission, bank.readout))
        h = .625
        transition = np.array([[[1-h, h], [h, 1-h]]], dtype="<f4")
        altered.append(Belief(bank.prior, transition, bank.emission, bank.readout))
        p = .75+1/(1 << 17)
        emission = np.array([[[1-p, p], [p, 1-p]]], dtype="<f4")
        altered.append(Belief(bank.prior, bank.transition, emission, bank.readout))
        for model in altered:
            with self.subTest(identity=model.identity), self.assertRaises(ValueError):
                BoundNumericBank(archive(model), RUNTIME)

    def test_archive_metadata_and_duplicate_members_are_bound(self):
        bank, _ = compile_bank((.75,), (.125,))
        raw = archive(bank)
        bound = BoundNumericBank(raw, RUNTIME)
        changed_parent = Belief(bank.prior, bank.transition, bank.emission, bank.readout, parent="1"*64)
        other = BoundNumericBank(archive(changed_parent), RUNTIME)
        self.assertEqual(other.model_id, bound.model_id)
        self.assertEqual(other.config_id, bound.config_id)
        self.assertNotEqual(other.weights_id, bound.weights_id)
        with self.assertRaises(ValueError):
            other.restore(bound.checkpoint(bound.initial()))
        stream = io.BytesIO(raw)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(stream, "a") as z:
                z.writestr("prior.npy", z.read("prior.npy"))
        with self.assertRaises(ValueError):
            BoundNumericBank(stream.getvalue(), RUNTIME)

    def test_state_scope_genesis_and_mass_domains_reject(self):
        bank, _ = compile_bank((.75,), (.125,))
        bound = BoundNumericBank(archive(bank), RUNTIME)
        state = bound.initial()
        cases = [replace(state, model_id="1"*64), replace(state, weights_id="1"*64),
                 replace(state, config_id="1"*64), replace(state, runtime_id="1"*64),
                 replace(state, payload=bytearray(state.payload)),
                 replace(state, payload=encode_state([1], [1], 1)),
                 replace(state, payload=encode_state([Q30//2+1], [Q30//2-1]))]
        for candidate in cases:
            with self.subTest(state=candidate), self.assertRaises(ValueError):
                bound.validate(candidate)
        item = json.loads(bound.checkpoint(state))
        item["schema"] = "hepta.regime-belief-q30-bound-state.v1"
        with self.assertRaises(ValueError):
            bound.restore(canonical(item))


if __name__ == "__main__":
    unittest.main()
