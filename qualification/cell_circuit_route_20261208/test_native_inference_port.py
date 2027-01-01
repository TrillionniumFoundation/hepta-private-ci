"""Adapter contract tests; these do not claim a native model execution."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

from native_inference_port import NativeInferencePort, Q, action_contract_schema, strict_action


class ActionContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        # Construction verifies executable identity but never starts a process.
        self.binary = Path(sys.executable).resolve()
        self.binary_digest = hashlib.sha256(self.binary.read_bytes()).hexdigest()
        self.profile = {"profile": "hepta.native.cell-circuit.v2", "cases": [],
                        "router": {"input_width": 2},
                        "branches": [{"head": {"action_width": 4}}],
                        "minimum_margin_q24": 1,
                        "output_schema": action_contract_schema(tuple("ABCD"))}

    def port(self, profile, order, name):
        return NativeInferencePort(self.binary, self.binary_digest, profile,
                                   self.root / name, order)

    def test_reordered_action_labels_are_refused_before_dispatch(self):
        port = self.port(self.profile, tuple("ABCD"), "valid")
        self.assertEqual(strict_action([Q, 0, 0, 0], False, port.actions), "A")
        self.assertEqual(strict_action([Q, Q, 0, 0], False, port.actions), None)
        with self.assertRaisesRegex(ValueError, "ordered actions"):
            self.port(self.profile, tuple("DCBA"), "reordered")
        self.assertFalse((self.root / "reordered").exists())

    def test_changed_mapping_requires_a_different_native_schema(self):
        changed = copy.deepcopy(self.profile)
        changed["output_schema"] = action_contract_schema(tuple("DCBA"))
        original = self.port(self.profile, tuple("ABCD"), "original")
        reordered = self.port(changed, tuple("DCBA"), "changed")
        a = json.loads((original.output / "PORT_FREEZE.json").read_text())
        b = json.loads((reordered.output / "PORT_FREEZE.json").read_text())
        self.assertNotEqual(a["profile_sha256"], b["profile_sha256"])
        self.assertNotEqual(hashlib.sha256(a["profile"]["output_schema"].encode()).hexdigest(),
                            hashlib.sha256(b["profile"]["output_schema"].encode()).hexdigest())

    def test_mutation_after_freeze_is_refused_before_dispatch(self):
        for kind in ("actions", "profile"):
            with self.subTest(kind=kind):
                port = self.port(self.profile, tuple("ABCD"), kind)
                if kind == "actions":
                    port.actions = tuple("DCBA")
                else:
                    port.profile["output_schema"] = action_contract_schema(tuple("DCBA"))
                with self.assertRaisesRegex(ValueError, "frozen semantic contract"):
                    port.evaluate([Q, 0], "request:mutation")
                self.assertEqual(port.sequence, 0)
                self.assertFalse((port.output / "call-000000").exists())

    def test_ambiguous_legacy_schema_is_refused(self):
        changed = copy.deepcopy(self.profile)
        changed["output_schema"] = "hybrid-four-patch-actions-ABCD-unique-maximum-v1"
        with self.assertRaisesRegex(ValueError, "ordered actions"):
            self.port(changed, tuple("ABCD"), "legacy")
        self.assertFalse((self.root / "legacy").exists())

    def test_profile_generators_preserve_the_same_action_contract(self):
        from qualify_native import fixture
        from router_math import numerical_head, profile

        two_actions = fixture()
        two_actions["profile"] = "hepta.native.cell-circuit.v2"
        two_actions["cases"] = []
        encoder = hashlib.sha256(b"action-contract-generator-test").hexdigest()
        router = numerical_head("cell:router", encoder, 1,
                                [0] * (3 * 3072), [0, 0, Q // 2])
        child = numerical_head("cell:child", encoder, 4,
                               [0] * (6 * 3072), [Q, 0, 0, 0, 0, Q // 2])
        greedy = profile(encoder, router, [("A", child)], "first_maximum")
        strict = profile(encoder, router, [("A", child)], "strict_margin_1")
        for name, generated, order in (("fixture", two_actions, "AB"),
                                       ("greedy", greedy, "ABCD"),
                                       ("strict", strict, "ABCD")):
            with self.subTest(name=name):
                self.port(generated, tuple(order), "generated-" + name)
                with self.assertRaisesRegex(ValueError, "ordered actions"):
                    self.port(generated, tuple(reversed(order)), "reversed-" + name)
                self.assertFalse((self.root / ("reversed-" + name)).exists())

    def test_router_tie_and_child_action_tie_have_distinct_rules(self):
        from router_math import select_route

        schema = json.loads(action_contract_schema(tuple("ABCD"), "first_maximum", 0))
        self.assertEqual(schema["native_route_rule"]["selection"], "first_maximum")
        self.assertEqual(schema["semantic_action_rule"]["selection"], "strict_unique_maximum")
        self.assertEqual(select_route([Q, Q], False, "first_maximum"), 0)
        self.assertIsNone(select_route([Q, Q], False, "strict_margin_1"))
        self.assertIsNone(strict_action([Q, Q, 0, 0], False, tuple("ABCD")))
        self.assertIsNone(select_route([Q, Q], True, "first_maximum"))
        self.assertIsNone(strict_action([Q, 0, 0, 0], True, tuple("ABCD")))

    def test_native_route_rule_mismatch_is_refused_before_dispatch(self):
        for kind in ("rule", "margin", "unknown"):
            changed = copy.deepcopy(self.profile)
            if kind == "rule":
                changed.update(selection_rule="first_maximum", minimum_margin_q24=0)
            elif kind == "margin":
                changed["minimum_margin_q24"] = 2
            else:
                changed["selection_rule"] = "unknown"
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "native route"):
                self.port(changed, tuple("ABCD"), kind)
            self.assertFalse((self.root / kind).exists())


if __name__ == "__main__":
    unittest.main()
