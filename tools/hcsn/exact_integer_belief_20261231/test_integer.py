"""Focused admission, clock, exactness, capacity and identity regressions."""
from dataclasses import replace
from fractions import Fraction as F
import io
import json
import struct
import unittest
from unittest import mock
import zipfile

import numpy as np

from ..numeric_belief_20261231.model import Belief
from . import codec, oracle
from .model import ExactBank, StepRejected, read_model


def fixture(prior=(1, 1), p=.75, h=0, readout=None):
    return Belief(np.array([prior], dtype="<f4"),
        np.array([[[1-h, h], [h, 1-h]]], dtype="<f4"),
        np.array([[[1-p, p], [p, 1-p]]], dtype="<f4"),
        np.eye(2, dtype="<f4") if readout is None else readout)


class IntegerTests(unittest.TestCase):
    def test_reversal_never_extinguishes_and_matches_fraction(self):
        bank = ExactBank(fixture().dumps(), limbs=50, max_steps=49)
        state, joint = bank.initial(), oracle.initial(bank.model)
        for cursor, observation in enumerate([1]*24+[-1]*25):
            old = bank.checkpoint(state)
            nxt, evidence = bank.step(observation, state)
            joint, reference_evidence = oracle.step(bank.model, joint, cursor, observation)
            self.assertEqual(bank.joint(nxt), joint)
            self.assertEqual(evidence, reference_evidence)
            self.assertTrue(all(value > 0 for value in codec.decode_payload(nxt.payload)[3]))
            self.assertEqual(bank.checkpoint(state), old)
            state = nxt
        self.assertEqual(bank.outputs(state), (F(1, 4), F(3, 4)))
        with self.assertRaises(StepRejected) as caught:
            bank.step(1, state)
        self.assertEqual(caught.exception.status, 14)

    def test_first_observation_has_no_artificial_transition(self):
        bank = ExactBank(fixture(prior=(3, 1), h=.5).dumps(), limbs=3, max_steps=2)
        state, evidence = bank.step(1)
        self.assertEqual(bank.outputs(state), (F(9, 10), F(1, 10)))
        self.assertEqual(evidence, F(5, 8))
        state, evidence = bank.step(1, state)
        self.assertEqual(bank.outputs(state), (F(3, 4), F(1, 4)))
        self.assertEqual(evidence, F(1, 2))

    def test_extreme_stored_f32_prior_is_not_quantized(self):
        smallest = np.nextafter(np.float32(0), np.float32(1))
        largest = np.finfo(np.float32).max
        bank = ExactBank(fixture(prior=(smallest, largest)).dumps(), limbs=11, max_steps=1)
        self.assertEqual(bank.initial_scale, 1 << 149)
        self.assertEqual(bank.initial_masses[0], 1)
        self.assertEqual(bank.joint(bank.initial()), oracle.initial(bank.model))
        self.assertGreater(bank.initial_masses[1].bit_length(), 256)
        with self.assertRaises(ValueError):
            ExactBank(bank.weights, limbs=2, max_steps=1)

    def test_rejection_codes_and_atomic_envelope(self):
        config = codec.encode_config([49152], [0], 2)
        valid = codec.envelope(codec.encode_payload([1, 1], 1, 2, 1), bytes(range(16)))
        bad_parameter = config[:12]+struct.pack("<II", 0, 0)
        cases = [(config, valid, 2, 10), (config, valid, True, 10),
            (config+b"x", valid, 1, 10), (bad_parameter, valid, 1, 11),
            (config, codec.envelope(codec.encode_payload([0, 1], 1, 2, 1)), 1, 12),
            (config, codec.envelope(codec.encode_payload([1 << 32, 1], 1, 2, 1)), 1, 13),
            (bad_parameter, codec.envelope(codec.encode_payload([0, 0], 1, 2, codec.U32_MAX)), 1, 14),
            (config, codec.envelope(codec.encode_payload([0, 1 << 32], 1, 2, 1)), 1, 12),
            (config, codec.envelope(codec.encode_payload([1 << 32, 0], 1, 2, 1)), 1, 13)]
        for cfg, before, bit, expected in cases:
            with self.subTest(status=expected, bit=bit):
                status, after = codec.reference_step(cfg, before, bit)
                self.assertEqual(status, expected)
                self.assertEqual(after, before)

    def test_capacity_boundary_success_and_next_rejection(self):
        config = codec.encode_config([65535], [32768], 3)
        prior = codec.encode_payload([(1 << 64)-1, (1 << 64)-1], 1, 3, 1)
        before = codec.envelope(prior)
        status, after = codec.reference_step(config, before, 1)
        self.assertEqual(status, 0)
        payload = after[:len(prior)]
        k, limbs, cursor, masses = codec.decode_payload(payload)
        self.assertEqual((k, limbs, cursor), (1, 3, 2))
        self.assertEqual(max(value.bit_length() for value in masses), 96)
        self.assertEqual(after[len(prior):], payload[16:])
        self.assertEqual(codec.reference_step(config, after, 1), (13, after))

    def test_all_identity_fields_and_genesis_are_bound(self):
        bank = ExactBank(fixture().dumps(), limbs=3, max_steps=1)
        state = bank.initial()
        for field in ("model_id", "weights_id", "config_id", "budget_id", "runtime_id"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bank.validate(replace(state, **{field: "0"*64}))
        altered = codec.encode_payload([2, 1], 1, 3, 0)
        with self.assertRaises(ValueError):
            bank.validate(replace(state, payload=altered))
        edited = ExactBank(fixture(p=.625).dumps(), limbs=3, max_steps=1)
        with self.assertRaises(ValueError):
            edited.validate(state)
        tighter = ExactBank(bank.weights, limbs=3, max_steps=2)
        with self.assertRaises(ValueError):
            tighter.validate(state)
        with self.assertRaises(AttributeError):
            bank.max_steps = 2

    def test_checkpoint_exact_schema_hash_and_cold_roundtrip(self):
        bank = ExactBank(fixture().dumps(), limbs=3, max_steps=2)
        state, _ = bank.step(1)
        checkpoint = bank.checkpoint(state)
        fresh = ExactBank(bank.weights, limbs=3, max_steps=2)
        self.assertEqual(fresh.restore(checkpoint), state)
        item = json.loads(checkpoint)
        item["payload_hex"] = item["payload_hex"][:-2]+"01"
        with self.assertRaises(ValueError):
            fresh.restore(json.dumps(item).encode())
        with self.assertRaises(ValueError):
            fresh.restore(checkpoint[:-1]+b',"schema":"hepta.exact-integer-belief-state.v1"}')

    def test_every_word_of_profile_is_admitted(self):
        non_grid = float(np.nextafter(np.float32(.75), np.float32(1)))
        with self.assertRaises(ValueError):
            ExactBank(fixture(p=non_grid).dumps())
        with self.assertRaises(ValueError):
            ExactBank(fixture(readout=np.array([[1, .25], [0, 1]], dtype="<f4")).dumps())
        base = fixture()
        altered = Belief(base.prior, np.array([[[.75, .5], [.25, .5]]], dtype="<f4"), base.emission, base.readout)
        with self.assertRaises(ValueError):
            ExactBank(altered.dumps())

    def test_hostile_shape_extent_is_rejected_before_array_creation(self):
        valid = fixture().dumps()
        header = io.BytesIO()
        np.lib.format.write_array_header_1_0(header, dict(descr="<f4", fortran_order=False, shape=(1000000000,)))
        stream = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(valid)) as original, zipfile.ZipFile(stream, "w") as rewritten:
            rewritten.writestr("prior.npy", header.getvalue())
            for name in original.namelist():
                if name != "prior.npy":
                    rewritten.writestr(name, original.read(name))
        with mock.patch.object(np, "frombuffer", side_effect=AssertionError("array creation reached")):
            with self.assertRaisesRegex(ValueError, "extent"):
                read_model(stream.getvalue())


if __name__ == "__main__":
    unittest.main()
