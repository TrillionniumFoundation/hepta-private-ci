#!/usr/bin/env python3
"""Cross-module contract test for control.engineering -> learning.plasticity.

This test intentionally validates the canonical readiness registry and the native
projection together. A prose mention alone cannot satisfy the contract.
"""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROTOCOLS = ROOT / "docs/readiness/PROTOCOLS.json"
POLICY_SOURCE = ROOT / "codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs"
GENERATOR_SOURCE = ROOT / "codex-rs/hepta-plasticity/src/generator_v3.rs"
SELF_ITERATION_SOURCE = ROOT / "codex-rs/hepta-agentd/src/self_iteration.rs"


class MutationGrammarPlasticityContractTest(unittest.TestCase):
    def setUp(self) -> None:
        registry = json.loads(PROTOCOLS.read_text(encoding="utf-8"))
        self.assertEqual(
            registry["schema"],
            "hepta.implementation-readiness-protocol-registry.v1",
        )
        matches = [
            protocol
            for protocol in registry["protocols"]
            if protocol.get("id") == "MutationGrammarManifestV1"
        ]
        self.assertEqual(len(matches), 1, "grammar protocol must be unique")
        self.protocol = matches[0]
        self.policy_source = POLICY_SOURCE.read_text(encoding="utf-8")
        self.generator_source = GENERATOR_SOURCE.read_text(encoding="utf-8")
        self.iteration_source = SELF_ITERATION_SOURCE.read_text(encoding="utf-8")

    def test_canonical_owner_consumer_and_authority_are_unambiguous(self) -> None:
        protocol = self.protocol
        self.assertEqual(protocol["owner"], "control.engineering")
        self.assertIn("learning.plasticity", protocol["consumers"])
        self.assertEqual(protocol["canonicalEncoding"], "canonical_json_utf8")
        self.assertTrue(protocol["denyUnknownCriticalFields"])
        self.assertEqual(protocol["authorityDelta"], "none")
        self.assertIn("semantic_digest_stable", protocol["invariants"])
        self.assertIn("unknown_critical_fields_rejected", protocol["invariants"])

        fields = {field["name"]: field for field in protocol["fields"]}
        semantic = fields["semanticDigest"]
        self.assertEqual(semantic["type"], "sha256")
        self.assertTrue(semantic["required"])
        self.assertEqual(semantic["maxBytes"], 64)

    def test_native_projection_requires_and_hashes_exact_semantic_digest(self) -> None:
        source = self.policy_source
        required_fragments = (
            "pub mutation_grammar_digest: Digest32",
            "EmptyMutationGrammar",
            "if mutation_grammar_digest.is_zero()",
            "bytes.extend_from_slice(policy.mutation_grammar_digest.as_array())",
            "policy.mutation_grammar_digest.is_zero()",
        )
        for fragment in required_fragments:
            self.assertIn(fragment, source)

        # The generator must verify the typed projection rather than accepting a
        # detached digest as authorization.
        self.assertIn("verify_parameter_mutation_policy_v1", self.generator_source)
        self.assertIn("authorize_parameter_mutation_v1", self.generator_source)
        self.assertIn("profile.mutation_policy.policy_digest", self.generator_source)

    def test_frozen_iteration_binds_same_grammar_digest(self) -> None:
        source = self.iteration_source
        self.assertIn("submission.envelope.grammar_digest", source)
        self.assertIn("coverage.mutation_grammar_digest", source)
        self.assertIn(
            "mutation_policy\n                .mutation_grammar_digest",
            source,
        )
        self.assertIn("frozen parameter iteration", source)

    def test_grammar_schema_has_one_exact_semantic_digest(self) -> None:
        protocol = self.protocol
        semantic = [
            field
            for field in protocol["fields"]
            if field.get("name") == "semanticDigest"
        ]
        self.assertEqual(len(semantic), 1)
        self.assertEqual(
            semantic[0],
            {
                "name": "semanticDigest",
                "type": "sha256",
                "required": True,
                "maxBytes": 64,
            },
        )
        self.assertIs(semantic[0]["required"], True)
        self.assertIs(protocol["denyUnknownCriticalFields"], True)
        self.assertIn("authority_delta_none", protocol["invariants"])

    def test_native_projection_keeps_one_grammar_field_and_protected_surface(
        self,
    ) -> None:
        source = self.policy_source
        self.assertEqual(
            len(re.findall(r"pub mutation_grammar_digest: Digest32", source)), 1
        )
        self.assertIn(
            "rule.surface != ParameterMutationSurfaceV1::LearnableParameter",
            source,
        )

    def test_frozen_parameter_grammar_mismatches_reach_binding_rejection(self) -> None:
        function = re.search(
            r"fn validate_parameter_source_bindings\b[\s\S]*?\n\}",
            self.iteration_source,
        )
        self.assertIsNotNone(function)
        binding = re.compile(
            r"if\s+submission\.envelope\.objective_digest\s*"
            r"!=\s*request\.admission\.objective_digest"
            r"\s*\|\|\s*submission\.envelope\.grammar_digest\s*"
            r"!=\s*coverage\.mutation_grammar_digest"
            r"\s*\|\|\s*submission\.envelope\.grammar_digest\s*!=\s*request"
            r"\s*\.\s*generator_profile\s*\.\s*mutation_policy"
            r"\s*\.\s*mutation_grammar_digest"
            r"[^{}]*\{\s*return\s+Err\(\s*SelfIterationPlasticityErrorV1::Binding\("
            r'\s*"frozen parameter iteration"\s*,?\s*\)\s*\)\s*;\s*\}'
        )
        self.assertRegex(function.group(0), binding)


if __name__ == "__main__":
    unittest.main(verbosity=2)
