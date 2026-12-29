"""Independent integer and source-contract checks for the constructor adapter.

These tests do not claim to execute CellHeadV1 or adopt a runtime owner.
"""

import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .export_cell import (
    IDENTITY_ENCODER_DIGEST, POPULATION_PATH, POPULATION_SHA256,
    Q24, SOURCE_PATH, SOURCE_SHA256, canonical_head_digest,
    constructor_adapter, domain_bounds_q24, evaluate_integer_reference,
    export_cell, export_population, population_adapter, quantize_features,
)
from .model import Event, FEATURE_NAMES, ROLES, StemCell


def independent_scores(args, features):
    # Fraction.__int__ truncates signed rationals toward zero independently of
    # the implementation's abs//sign arithmetic.
    return [int(Fraction(args["bias_q24"][r] * Q24 + sum(
        int(features[c]) * args["weights_q24"][r * 26 + c] for c in range(26)), Q24))
        for r in range(6)]


def independent_digest(args):
    def u64(value):
        return value.to_bytes(8, "big", signed=False)
    def i64(value):
        return value.to_bytes(8, "big", signed=True)
    identity = args["cell_id"].encode("utf-8")
    parts = [b"hepta.neuron.cell-head.v1", u64(len(identity)), identity,
             u64(args["generation"]), bytes.fromhex(args["encoder_digest"]),
             u64(26), u64(4), i64(args["abstain_threshold_q24"])]
    for values in (args["weights_q24"], args["bias_q24"]):
        parts.append(u64(len(values)))
        parts.extend(i64(value) for value in values)
    return hashlib.sha256(b"".join(parts)).hexdigest()


class CellConstructorExportTests(unittest.TestCase):
    def setUp(self):
        self.model = StemCell.direct(scope="constructor-export-test")
        # This is an explicit test binding, not a registered runtime encoder.
        self.binding = dict(cell_id="cell:hcsn-decision", encoder_digest="4a" * 32,
                            runtime_generation=1, abstain_threshold_q24=Q24 // 2)

    def describe(self, model=None, **overrides):
        return constructor_adapter(self.model if model is None else model,
                                   **(self.binding | overrides))

    def test_source_identity_shape_semantics_and_canonical_digest(self):
        description = self.describe()
        args = description["constructor"]
        source = Path(__file__).resolve().parents[3] / SOURCE_PATH
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), SOURCE_SHA256)
        self.assertEqual((args["input_width"], args["action_width"]), (26, 4))
        self.assertEqual(len(args["weights_q24"]), 156)
        self.assertEqual(args["bias_q24"], [0] * 6)
        self.assertEqual(args["head_digest"], independent_digest(args))
        self.assertEqual([r["source_role"] for r in description["rows"][:5]],
                         ["Decision"] * 4 + ["Value"])
        self.assertEqual(description["rows"][5]["feature_index"], 4)
        self.assertEqual(description["source_model"]["generation"], 0)
        self.assertEqual(args["generation"], 1)
        self.assertFalse(description["runtime_owner_adopted"])
        self.assertFalse(description["rust_execution_verified"])
        self.assertIn("not a runtime wire codec", description["description_kind"])
        self.assertNotIn("optimizer_steps", description)

    def test_coefficients_match_independent_explicit_formulas(self):
        rows = [[0] * 26 for _ in range(6)]
        terms = [
            {"ready_0": "1", "bias": "-3/5", "memory_0_2": "-3/10",
             "risk": "-1/2", "evidence": "1/5", "budget": "1/10"},
            {}, {"uncertainty": "1", "bias": "-1/2", "evidence": "-1/5"},
            {"progress": "1", "bias": "-19/20"},
            {"progress": "1", "evidence": "1/2", "risk": "-1/2", "memory_0_2": "-1/2"},
            {"uncertainty": "1"},
        ]
        for r, terms_for_row in enumerate(terms):
            for name, value in terms_for_row.items():
                rows[r][FEATURE_NAMES.index(name)] = round(Fraction(value) * Q24)
        actual = self.describe()["constructor"]["weights_q24"]
        self.assertEqual(actual, [value for row in rows for value in row])

    def test_real_dynamic_features_produce_six_integer_readouts(self):
        description = self.describe()
        events = [Event(risk=.91, evidence=.13, uncertainty=.73, dt=21.3),
                  Event(risk=.07, evidence=.82, progress=.43, uncertainty=.37, dt=1.71),
                  Event(risk=.21, evidence=.67, progress=.97, uncertainty=.50, dt=.13)]
        steps, _ = self.model.run(events)
        for step in steps:
            features = quantize_features(step.features)
            result = evaluate_integer_reference(description, features)
            expected = independent_scores(description["constructor"], features)
            self.assertEqual(result["scores_q24"], expected)
            self.assertEqual(len(expected), 6)
            self.assertEqual(result["action_logits_q24"], expected[:4])
            self.assertEqual(result["value_q24"], expected[4])
            self.assertEqual(result["uncertainty_q24"], features[4])
            floating = np.r_[step.heads["Decision"], step.heads["Value"][0], step.features[4]]
            np.testing.assert_allclose(np.array(expected) / Q24, floating, rtol=0, atol=4e-7)

    def test_exact_domain_extrema_and_strict_abstention_boundary(self):
        description = self.describe()
        args = description["constructor"]
        bounds = domain_bounds_q24(args)
        self.assertLessEqual(max(abs(v) for pair in bounds for v in pair), 8 * Q24)
        self.assertEqual(bounds[-1], [0, Q24])
        for r, (low, high) in enumerate(bounds):
            row = args["weights_q24"][r * 26:(r + 1) * 26]
            for choose_positive, expected in ((False, low), (True, high)):
                features = [Q24] + [Q24 if (w > 0 if choose_positive else w < 0) else 0 for w in row[1:]]
                self.assertEqual(evaluate_integer_reference(description, features)["scores_q24"][r], expected)
        for uncertainty, abstain in ((Q24 // 2, False), (Q24 // 2 + 1, True)):
            features = [Q24] + [0] * 25
            features[4] = uncertainty
            self.assertEqual(evaluate_integer_reference(description, features)["abstain"], abstain)

    def test_actual_edited_weights_and_signed_rounding(self):
        weights = np.array(self.model.weights)
        decision = ROLES.index("Decision")
        weights[decision, 0] = 0
        weights[decision, 0, 1] = -1 / Q24
        weights[decision, 2, 4] = 2
        weights[ROLES.index("Communication")] = 8
        edited = self.model.with_weights(weights)
        description = self.describe(edited, runtime_generation=2)
        self.assertEqual(description["source_model"]["model_id"], edited.model_id)
        self.assertEqual(description["constructor"]["weights_q24"][2 * 26 + 4], 2 * Q24)
        features = [Q24, 1] + [0] * 24
        result = evaluate_integer_reference(description, features)
        self.assertEqual(result["scores_q24"][0], 0)  # -1 / Q truncates to zero, not -1.
        self.assertEqual(result["scores_q24"], independent_scores(description["constructor"], features))
        self.assertFalse(np.shares_memory(self.model.weights, edited.weights))
        ties = np.zeros(26)
        ties[0], ties[1], ties[2] = 1, .5 / Q24, 1.5 / Q24
        self.assertEqual(quantize_features(ties)[1:3], [0, 2])

    def test_reject_invalid_bindings_unsupported_roles_and_unsafe_domain(self):
        bad_bindings = ({"runtime_generation": 0}, {"runtime_generation": 1 << 64},
                        {"runtime_generation": True}, {"encoder_digest": "00" * 32},
                        {"encoder_digest": "AA" * 32}, {"cell_id": "cell/unsafe"},
                        {"cell_id": "x" * 129}, {"abstain_threshold_q24": -1})
        for binding in bad_bindings:
            with self.subTest(binding=binding), self.assertRaises(ValueError):
                self.describe(**binding)
        with self.assertRaises(ValueError):
            self.describe(self.model.differentiate("MemoryRead"))
        weights = np.array(self.model.weights)
        weights[ROLES.index("Decision"), 0] = 8
        with self.assertRaisesRegex(ValueError, "output bound"):
            self.describe(self.model.with_weights(weights))
        for bad_value in (-1., 1.01, float("nan"), float("inf")):
            features = np.zeros(26)
            features[0], features[1] = 1, bad_value
            with self.assertRaises(ValueError):
                quantize_features(features)

    def test_constructor_tamper_and_feature_domain_fail_closed(self):
        description = self.describe()
        features = [Q24] + [0] * 25
        tampered = copy.deepcopy(description)
        tampered["constructor"]["weights_q24"][0] += 1
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            evaluate_integer_reference(tampered, features)
        args = tampered["constructor"]
        args["weights_q24"][-22] = -Q24
        args["head_digest"] = canonical_head_digest(args)
        with self.assertRaisesRegex(ValueError, "uncertainty"):
            evaluate_integer_reference(tampered, features)
        for index, value in ((0, Q24 - 1), (1, -1), (1, Q24 + 1), (1, True), (1, .5)):
            bad = list(features)
            bad[index] = value
            with self.assertRaises(ValueError):
                evaluate_integer_reference(description, bad)

    def test_export_is_reviewable_new_description_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cell_head_constructor.json"
            description = export_cell(self.model, path, **self.binding)
            self.assertEqual(json.loads(path.read_text()), description)
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                export_cell(self.model, path, **self.binding)
            self.assertEqual(path.read_bytes(), before)

    def test_existing_population_payload_keeps_exact_serde_shape_and_identity_encoder(self):
        binding = dict(cell_id="cell:hcsn-decision", principal_id="principal:local",
                       scope_id="scope:hcsn-test", runtime_generation=1)
        bundle = population_adapter(self.model, **binding)
        population, description = bundle["population"], bundle["description"]
        source = Path(__file__).resolve().parents[3] / POPULATION_PATH
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), POPULATION_SHA256)
        self.assertEqual(set(population), {"context", "encoder_generation", "input_width", "heads"})
        self.assertEqual(set(population["context"]), {"principal_id", "scope_id"})
        self.assertEqual(set(population["heads"][0]),
                         {"cell_id", "action_width", "weights_q24", "bias_q24", "abstain_threshold_q24"})
        self.assertEqual((population["input_width"], population["encoder_generation"]), (26, 1))
        self.assertEqual(description["constructor"]["encoder_digest"], IDENTITY_ENCODER_DIGEST)
        self.assertEqual(IDENTITY_ENCODER_DIGEST,
                         hashlib.sha256(b"hepta.native-population.identity-q24-encoder.v1").hexdigest())
        self.assertEqual(description["constructor"]["head_digest"],
                         independent_digest(description["constructor"]))
        self.assertFalse(description["existing_consumer"]["rust_execution_verified"])
        self.assertFalse(description["existing_consumer"]["installed"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "existing_population.json"
            exported = export_population(self.model, path, **binding)
            self.assertEqual(json.loads(path.read_text()), exported["population"])
            with self.assertRaises(FileExistsError):
                export_population(self.model, path, **binding)
        with self.assertRaises(ValueError):
            population_adapter(self.model, **(binding | {"scope_id": "bad/scope"}))


if __name__ == "__main__":
    unittest.main()
