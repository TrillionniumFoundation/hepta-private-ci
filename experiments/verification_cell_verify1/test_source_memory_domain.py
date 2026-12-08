"""New recovery-epoch boundary tests; no candidate execution or fresh labels."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .model_protocol import canonical, digest, file_sha
from .source_memory_cold import load_checkpoint
from .source_memory_domain import assess_binding, legacy_binding, statement_for, unknown_finite_contract, validate_contract, verify_receipt
from .source_memory_domain.receipts import SCHEMA as RECEIPT_SCHEMA


CHECKPOINT_SHA = "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99"


def domain():
    target = unknown_finite_contract()
    target["domain"] = dict(status="declared", arguments=[dict(type="number", minimum=-8, maximum=8)],
                            distribution=dict(id="test.public.numeric-domain", version="1"))
    return target


def signed(binding, key=None):
    # A public deterministic test key; deliberately no authority registration.
    key = key or Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    statement = statement_for(binding)
    return dict(schema=RECEIPT_SCHEMA, algorithm="Ed25519", statement=statement,
                public_key_hex=key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex(),
                signature_hex=key.sign(canonical(statement).encode()).hex())


def binding():
    result = legacy_binding("1"*64, "2"*64,
                            dict(data_sha256="3"*64, sha256="4"*64, source_groups=["dev/0"], slope=1, bias=0), "5"*64)
    result.update(original_train_domain=domain(), original_calibration_domain=domain())
    result["receipt"] = signed(result)
    return result


class PublicContracts(unittest.TestCase):
    def test_unknown_is_explicit_without_reconstructed_instances(self):
        target = unknown_finite_contract()
        self.assertEqual(validate_contract(target), target)
        target["domain"]["inputs"] = [[1]]
        with self.assertRaises(ValueError):
            validate_contract(target)

    def test_declared_types_are_bounded_copied_and_round_trip(self):
        target = domain()
        target["domain"]["arguments"].append(dict(type="array", min_length=0, max_length=20,
                                                 items=dict(type="string", min_length=0, max_length=None)))
        restored = validate_contract(json.loads(canonical(target)))
        target["domain"]["arguments"][0]["maximum"] = 9
        self.assertEqual(restored["domain"]["arguments"][0]["maximum"], 8)

    def test_hidden_fields_and_authority_flags_have_no_public_slot(self):
        for level in ("root", "domain", "distribution", "argument"):
            for field in ("inputs", "hidden_tests", "goal_error", "owner_verified"):
                target = domain()
                selected = {"root": target, "domain": target["domain"],
                            "distribution": target["domain"]["distribution"],
                            "argument": target["domain"]["arguments"][0]}[level]
                selected[field] = [1]
                with self.subTest(level=level, field=field), self.assertRaises(ValueError):
                    validate_contract(target)

    def test_invalid_numeric_bounds_and_lengths_fail_closed(self):
        bad = [dict(type="number", minimum=value, maximum=8) for value in (True, float("nan"), float("inf"), 10**400, 9)]
        bad += [dict(type="integer", minimum=0.5, maximum=8), dict(type="string", min_length=True, max_length=4),
                dict(type="array", min_length=8, max_length=2, items=dict(type="integer", minimum=None, maximum=None))]
        for argument in bad:
            target = domain()
            target["domain"]["arguments"] = [argument]
            with self.subTest(argument=argument), self.assertRaises(ValueError):
                validate_contract(target)

    def test_depth_argument_count_and_identifiers_are_bounded(self):
        target = domain()
        for _ in range(5):
            target["domain"]["arguments"] = [dict(type="array", min_length=0, max_length=2, items=target["domain"]["arguments"][0])]
        with self.assertRaises(ValueError):
            validate_contract(target)
        for arguments, identifier in (([], "valid"), ([{}]*5, "valid"), (domain()["domain"]["arguments"], "x"*129)):
            target = domain()
            target["domain"]["arguments"] = arguments
            target["domain"]["distribution"]["id"] = identifier
            with self.assertRaises(ValueError):
                validate_contract(target)

    def test_universal_target_does_not_inherit_finite_test_scope(self):
        target = domain()
        target["event"] = "universal_semantic_claim"
        self.assertEqual(assess_binding(binding(), target)["status"], "UNSUPPORTED_UNIVERSAL_CLAIM")
        for event in ("correctness", [], True):
            target["event"] = event
            with self.assertRaises(ValueError):
                validate_contract(target)


class SignedIntegrity(unittest.TestCase):
    def test_real_ed25519_signature_is_mathematically_verified(self):
        bound = binding()
        result = verify_receipt(bound["receipt"], statement_for(bound))
        self.assertTrue(result["signature_valid"] and result["statement_matches"])
        self.assertFalse(result["native_authority"])

    def test_message_mutation_breaks_the_actual_signature(self):
        bound = binding()
        receipt = deepcopy(bound["receipt"])
        receipt["statement"]["checkpoint_sha256"] = "9"*64
        result = verify_receipt(receipt, receipt["statement"])
        self.assertFalse(result["signature_valid"])
        self.assertTrue(result["statement_matches"])

    def test_other_public_key_cannot_verify_the_original_signature(self):
        bound = binding()
        receipt = deepcopy(bound["receipt"])
        other = Ed25519PrivateKey.from_private_bytes(bytes(reversed(range(32))))
        receipt["public_key_hex"] = other.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
        self.assertFalse(verify_receipt(receipt, statement_for(bound))["integrity_verified"])

    def test_malformed_envelopes_and_trust_flags_are_rejected(self):
        for field, value in (("algorithm", "SHA256"), ("signature_hex", "a"*127), ("public_key_hex", "z"*64), ("owner_verified", True)):
            receipt = binding()["receipt"]
            receipt[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_receipt(receipt, {})

    def test_valid_signature_does_not_replace_exact_expected_identity(self):
        bound = binding()
        expected = statement_for(bound)
        expected["training_dataset_sha256"] = "8"*64
        result = verify_receipt(bound["receipt"], expected)
        self.assertTrue(result["signature_valid"])
        self.assertFalse(result["integrity_verified"])


class OriginalBindings(unittest.TestCase):
    def test_real_53d_checkpoint_has_no_retrospective_domain(self):
        path = Path(__file__).resolve().parents[2]/"qualification/cell-continuation-20261207/source-memory-confirmation-v1/frozen/CHECKPOINT.json"
        saved, memories = load_checkpoint(path, CHECKPOINT_SHA)
        bound = legacy_binding(file_sha(path), "2"*64, saved["calibration"], saved["original_training_sha256"])
        result = assess_binding(bound, unknown_finite_contract())
        self.assertEqual((result["status"], result["qualified_risk"], len(memories["identity"].records)), ("UNBOUND", None, 60))
        self.assertIsNone(bound["original_train_domain"])
        self.assertIsNone(bound["original_calibration_domain"])

    def test_complete_mapping_metadata_is_bound_not_only_legacy_self_hash(self):
        mapping = dict(data_sha256="3"*64, sha256="4"*64, source_groups=["dev/0"], slope=1, bias=0)
        first = legacy_binding("1"*64, "2"*64, mapping, "5"*64)
        for field, value in (("data_sha256", "6"*64), ("source_groups", ["dev/1"]), ("sha256", "7"*64)):
            changed = dict(mapping, **{field: value})
            second = legacy_binding("1"*64, "2"*64, changed, "5"*64)
            self.assertNotEqual(first["calibration_mapping_canonical_sha256"], second["calibration_mapping_canonical_sha256"])

    def test_signed_equal_declarations_still_have_no_native_credit(self):
        result = assess_binding(binding(), domain())
        self.assertEqual((result["status"], result["qualified_risk_scope"], result["qualified_risk"], result["native_authority"]),
                         ("CONSISTENT_UNANCHORED", False, None, False))

    def test_each_learner_identity_is_covered_by_the_signature_join(self):
        for field in ("checkpoint_sha256", "risk_estimator_sha256", "calibration_mapping_canonical_sha256", "training_dataset_sha256", "calibration_dataset_sha256"):
            bound = binding()
            bound[field] = "9"*64
            with self.subTest(field=field):
                self.assertEqual(assess_binding(bound, domain())["status"], "INVALID_INTEGRITY")

    def test_changed_current_bounds_or_distribution_prevents_transfer(self):
        for variant in ("bound", "version"):
            target = domain()
            if variant == "bound":
                target["domain"]["arguments"][0]["maximum"] = 1_000_000_000
            else:
                target["domain"]["distribution"]["version"] = "2"
            self.assertEqual(assess_binding(binding(), target)["status"], "DOMAIN_MISMATCH")

    def test_each_original_split_requires_a_matching_known_domain(self):
        for field in ("original_train_domain", "original_calibration_domain"):
            bound = binding()
            bound[field] = unknown_finite_contract()
            bound["receipt"] = signed(bound)
            self.assertEqual(assess_binding(bound, domain())["status"], "UNKNOWN_DOMAIN")
            bound[field] = domain()
            bound[field]["domain"]["distribution"]["version"] = "2"
            bound["receipt"] = signed(bound)
            self.assertEqual(assess_binding(bound, domain())["status"], "DOMAIN_MISMATCH")

    def test_absent_receipt_or_domain_cannot_be_replaced_by_a_flag(self):
        for field in ("receipt", "original_train_domain", "original_calibration_domain"):
            bound = binding()
            bound[field] = None
            self.assertEqual(assess_binding(bound, domain())["status"], "UNBOUND")
        bound = binding()
        bound["owner_verified"] = True
        with self.assertRaises(ValueError):
            assess_binding(bound, domain())

    def test_fresh_caller_key_and_matching_receipt_never_create_authority(self):
        bound = binding()
        bound["receipt"] = signed(bound, Ed25519PrivateKey.generate())
        result = assess_binding(bound, domain())
        self.assertTrue(result["integrity"]["integrity_verified"])
        self.assertFalse(result["native_authority"] or result["qualified_risk_scope"])
        self.assertIsNone(result["qualified_risk"])
        self.assertEqual(assess_binding(bound, unknown_finite_contract())["status"], "UNKNOWN_DOMAIN")


if __name__ == "__main__":
    unittest.main()
