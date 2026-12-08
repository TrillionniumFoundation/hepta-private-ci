"""Joint-law counterexamples and binding checks; zero candidate execution."""

from copy import deepcopy
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .model_protocol import canonical, digest
from .source_memory_domain import legacy_binding, unknown_finite_contract
from .source_memory_domain.finite_event import (REPLACEMENT, aggregate_observed_checks, assess_finite_binding,
    finite_binding_from_legacy, finite_statement_for, unknown_finite_contract_v3, validate_finite_contract_v3)
from .source_memory_domain.receipts import SCHEMA as RECEIPT_SCHEMA


def event(law="iid_with_replacement"):
    result = unknown_finite_contract_v3()
    result["domain"] = dict(status="declared", arguments=[dict(type="integer", minimum=-333333334, maximum=2)],
                          distribution=dict(id="public.four-point", version="1"))
    identity = dict(id="public.sampler", revision="1", source_manifest_sha256="1"*64, runtime_semantics_sha256="2"*64)
    result["test_protocol"] = dict(status="declared", revision="1", planned_check_count=4, execution="sequential",
        marginal=dict(id="public.four-point", version="1", descriptor_sha256="3"*64, kind="uniform_finite_population", population_size=4),
        joint_sampling=dict(law=law, revision="1", replacement=REPLACEMENT[law], suite_randomness="fresh_suite"),
        sampler=identity, stopping=dict(rule="fixed_count", interruption="preserve_partial"),
        aggregation=dict(target="any_failure", revision="1", incomplete_suite="unknown_unless_observed_failure"),
        checker=dict(identity, id="public.exact-checker", public_specification_sha256="4"*64,
                     value_comparison="exact_builtin_type_and_value_v1", exception="failure", timeout="unknown", transport="unknown"))
    return result


def sign(binding):
    key = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    statement = finite_statement_for(binding)
    return dict(schema=RECEIPT_SCHEMA, algorithm="Ed25519", statement=statement,
                public_key_hex=key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex(),
                signature_hex=key.sign(canonical(statement).encode()).hex())


def bound(target=None):
    old = legacy_binding("5"*64, "6"*64, dict(data_sha256="7"*64, slope=1), "8"*64)
    binding = finite_binding_from_legacy(old)
    binding.update(original_train_event=deepcopy(target or event()), original_calibration_event=deepcopy(target or event()))
    binding["receipt"] = sign(binding)
    return binding


class FiniteEventTests(unittest.TestCase):
    def test_same_marginal_and_n_do_not_make_three_joint_laws_equal(self):
        targets = [event(law) for law in REPLACEMENT]
        self.assertEqual(len({digest(value) for value in targets}), 3)
        self.assertEqual([value["domain"] for value in targets], [targets[0]["domain"]]*3)
        self.assertEqual([value["test_protocol"]["planned_check_count"] for value in targets], [4]*3)
        for target in targets[1:]:
            self.assertEqual(assess_finite_binding(bound(), target)["status"], "EVENT_CONTRACT_MISMATCH")

    def test_each_budget_checker_revision_and_sampling_component_is_bound(self):
        mutations = [(("planned_check_count",), 1), (("revision",), "2"),
            (("marginal", "descriptor_sha256"), "a"*64), (("sampler", "revision"), "2"),
            (("sampler", "source_manifest_sha256"), "a"*64), (("sampler", "runtime_semantics_sha256"), "a"*64),
            (("checker", "revision"), "2"), (("checker", "source_manifest_sha256"), "a"*64),
            (("checker", "runtime_semantics_sha256"), "a"*64), (("checker", "public_specification_sha256"), "a"*64),
            (("checker", "exception"), "unknown"), (("checker", "timeout"), "failure"), (("stopping", "rule"), "first_failure")]
        for path, replacement in mutations:
            target = event()
            part = target["test_protocol"]
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = replacement
            with self.subTest(path=path):
                self.assertNotEqual(digest(target), digest(event()))
                self.assertEqual(assess_finite_binding(bound(), target)["status"], "EVENT_CONTRACT_MISMATCH")

    def test_missing_protocol_fields_hidden_inputs_and_authority_flags_rejected(self):
        for key in event()["test_protocol"]:
            target = event()
            del target["test_protocol"][key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                validate_finite_contract_v3(target)
        for part in ("marginal", "joint_sampling", "checker", "sampler", "stopping", "aggregation"):
            for key in ("hidden_inputs", "owner_verified"):
                target = event()
                target["test_protocol"][part][key] = True
                with self.subTest(part=part, key=key), self.assertRaises(ValueError):
                    validate_finite_contract_v3(target)

    def test_count_law_replacement_marginal_and_aggregation_contradictions_rejected(self):
        variants = []
        for count in (True, 0, 1_000_001, 1.5):
            target = event()
            target["test_protocol"]["planned_check_count"] = count
            variants.append(target)
        target = event("uniform_without_replacement")
        target["test_protocol"]["planned_check_count"] = 5
        variants.append(target)
        for section, key, value in (("joint_sampling", "replacement", "without_replacement"),
            ("joint_sampling", "revision", "2"), ("joint_sampling", "suite_randomness", "fixed_seed_reused"),
            ("marginal", "version", "different"), ("aggregation", "target", "failure_fraction"),
            ("checker", "value_comparison", "python_loose_equality"), ("checker", "transport", "pass")):
            target = event()
            target["test_protocol"][section][key] = value
            variants.append(target)
        for target in variants:
            with self.assertRaises(ValueError):
                validate_finite_contract_v3(target)

    def test_legacy_migration_never_fills_original_suite_from_current_domain(self):
        old = legacy_binding("5"*64, "6"*64, dict(data_sha256="7"*64), "8"*64)
        old.update(original_train_domain=unknown_finite_contract(), original_calibration_domain=unknown_finite_contract())
        binding = finite_binding_from_legacy(old)
        self.assertIsNone(binding["original_train_event"])
        self.assertIsNone(binding["original_calibration_event"])
        self.assertEqual(binding["legacy_binding_sha256"], digest(old))
        self.assertEqual(assess_finite_binding(binding, event())["status"], "UNBOUND")
        with self.assertRaises(ValueError):
            validate_finite_contract_v3(unknown_finite_contract())

    def test_current_unknown_domain_or_suite_cannot_recover_old_evidence(self):
        target = unknown_finite_contract_v3()
        self.assertEqual(assess_finite_binding(bound(), target)["status"], "UNKNOWN_DOMAIN")
        target["domain"] = event()["domain"]
        self.assertEqual(assess_finite_binding(bound(), target)["status"], "UNKNOWN_TEST_PROTOCOL")
        target["event"] = "universal_semantic_claim"
        with self.assertRaises(ValueError):
            validate_finite_contract_v3(target)

    def test_each_original_split_requires_the_complete_matching_event(self):
        for split in ("original_train_event", "original_calibration_event"):
            for value, status in ((None, "UNBOUND"), (event("one_draw_repeated"), "EVENT_CONTRACT_MISMATCH")):
                binding = bound()
                binding[split] = value
                binding["receipt"] = sign(binding)
                self.assertEqual(assess_finite_binding(binding, event())["status"], status)
            binding = bound()
            binding[split]["test_protocol"] = dict(status="unknown")
            binding["receipt"] = sign(binding)
            self.assertEqual(assess_finite_binding(binding, event())["status"], "UNKNOWN_TEST_PROTOCOL")
        binding = bound()
        binding["receipt"] = None
        self.assertEqual(assess_finite_binding(binding, event())["status"], "UNBOUND")

    def test_receipt_covers_event_and_every_learner_identity_without_authority(self):
        binding = bound()
        result = assess_finite_binding(binding, event())
        self.assertEqual((result["status"], result["qualified_risk"], result["native_authority"], result["descriptors_attested"]),
                         ("CONSISTENT_UNANCHORED", None, False, False))
        for key in ("checkpoint_sha256", "risk_estimator_sha256", "calibration_mapping_canonical_sha256",
                    "training_dataset_sha256", "calibration_dataset_sha256", "legacy_binding_sha256"):
            changed = deepcopy(binding)
            changed[key] = "b"*64
            self.assertEqual(assess_finite_binding(changed, event())["status"], "INVALID_INTEGRITY")
        target = event("one_draw_repeated")
        binding.update(original_train_event=target, original_calibration_event=target)
        self.assertEqual(assess_finite_binding(binding, target)["status"], "INVALID_INTEGRITY")

    def test_aggregation_preserves_unknowns_and_declared_exception_semantics(self):
        target = event()
        self.assertEqual([aggregate_observed_checks(target, labels) for labels in
            ([], ["value_match"], ["value_match"]*4, ["timeout"]*4, ["transport_error"]*4, ["exception"], ["value_mismatch"])],
            ["unknown", "unknown", "pass", "unknown", "unknown", "failure", "failure"])
        target["test_protocol"]["checker"]["exception"] = "unknown"
        self.assertEqual(aggregate_observed_checks(target, ["exception"]*4), "unknown")
        target["test_protocol"]["stopping"]["rule"] = "first_failure"
        with self.assertRaises(ValueError):
            aggregate_observed_checks(target, ["value_mismatch", "value_match"])
        for labels in (["value_match"]*5, ["caller_says_pass"], [True]):
            with self.assertRaises(ValueError):
                aggregate_observed_checks(target, labels)


if __name__ == "__main__":
    unittest.main()
