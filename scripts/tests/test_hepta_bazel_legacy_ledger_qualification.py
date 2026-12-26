"""Fail-closed checks for Bazel product-ledger and historical test-only wiring.

These assertions cover source wiring only. Real Bazel compile, signed admission,
witness durability and Agentd process replay remain mandatory separate checks.
"""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER_TEST_LABEL = (
    "//codex-rs/hepta-learning-ledger:hepta-learning-ledger-qualification-lib"
)
WORKER_TEST_LABEL = (
    "//codex-rs/hepta-infer-worker-host:"
    "hepta-infer-worker-host-generation-qualification-lib"
)


def _rule_keywords(source: str, rule: str, name: str):
    """Read one explicit rule without executing Starlark or accepting duplicates."""
    rules = []
    for statement in ast.parse(source).body:
        if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
            continue
        call = statement.value
        if not isinstance(call.func, ast.Name) or call.func.id != rule:
            continue
        names = [keyword.value for keyword in call.keywords if keyword.arg == "name"]
        if len(names) == 1 and ast.literal_eval(names[0]) == name:
            rules.append(call)
    if len(rules) != 1:
        raise ValueError("expected one named rule")
    keywords = {}
    for keyword in rules[0].keywords:
        if keyword.arg is None or keyword.arg in keywords:
            raise ValueError("ambiguous rule keyword")
        keywords[keyword.arg] = keyword.value
    return keywords


def _literal(node):
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            label = ast.literal_eval(key)
            if not isinstance(label, str) or label in result:
                raise ValueError("ambiguous replacement label")
            result[label] = _literal(value)
        return result
    return ast.literal_eval(node)


def qualifying_wiring(defs: str, agentd: str, ledger: str, fixture: str) -> bool:
    try:
        agentd_rule = _rule_keywords(agentd, "codex_rust_crate", "hepta-agentd")
        ledger_rule = _rule_keywords(
            ledger, "rust_library", "hepta-learning-ledger-qualification-lib"
        )
        replacements = _literal(agentd_rule["integration_test_dependency_replacements"])
        ledger_features = _literal(ledger_rule["crate_features"])
        test_only = _literal(ledger_rule["testonly"])
        use_unit_types = _literal(
            agentd_rule["integration_test_use_unit_test_dependencies"]
        )
        unit_types = agentd_rule["unit_test_dependency_replacements"]
    except (KeyError, SyntaxError, TypeError, ValueError):
        return False

    macro = defs.split("def codex_rust_crate(", 1)[-1]
    integration = macro.split("    for test in integration_tests:", 1)
    if len(integration) != 2:
        return False
    generated_tests = integration[1].split("def _integration_test_target_name(", 1)[0]

    # The Current graph uses one test-only type closure, then permits only
    # these three explicit per-target overrides. It does not permit an
    # arbitrary integration target or a different qualification library.
    expected_replacements = {
        "hepta-agentd-generation_neuron_calibration-test": {
            "//codex-rs/hepta-infer-worker-host": WORKER_TEST_LABEL,
        },
        "hepta-agentd-generation_plasticity_rejection-test": {
            "//codex-rs/hepta-infer-worker-host": WORKER_TEST_LABEL,
        },
        "hepta-agentd-plasticity_process_e2e-test": {
            "//codex-rs/hepta-learning-ledger": LEDGER_TEST_LABEL,
        },
    }
    return all(
        [
            "integration_test_dependency_replacements = {}" in macro,
            "integration_test_dependency_replacements_by_test = {}" in macro,
            'integration_tests = native.glob(["tests/*.rs"], allow_empty = True)'
            in macro,
            'fail("unknown integration_test_dependency_replacements key: {}"'
            in macro,
            'fail("unknown integration_test_dependency_replacements_by_test key: {}"'
            in macro,
            "test_name = _integration_test_target_name(name, test)" in generated_tests,
            "replacements = unit_test_dependency_replacements if integration_test_use_unit_test_dependencies else {}"
            in generated_tests,
            "replacements = replacements | integration_test_dependency_replacements_by_test.get(test_file_stem, {}) | integration_test_dependency_replacements.get(test_name, {})"
            in generated_tests,
            "test_deps = rust_test_dependencies(replacements, normal_dev = True) + local_test_deps + deps_extra"
            in generated_tests,
            generated_tests.count("deps = test_deps,") == 3,
            replacements == expected_replacements,
            "integration_test_dependency_replacements_by_test" not in agentd_rule,
            use_unit_types is True,
            isinstance(unit_types, ast.Name) and unit_types.id == "_UNIT_TEST_DEPENDENCIES",
            LEDGER_TEST_LABEL in agentd,
            "deps = all_crate_deps() + maybe_deps + deps_extra," in macro,
            test_only is True,
            ledger_features == [
                "qualification-legacy-write",
                "qualification-state-observation",
            ],
            # The product fixture still uses signed admission and an independent
            # witness even though its test graph has explicit qualification types.
            "LedgerWriter::from_durable(" in fixture,
            "LedgerWitnessStore::create(" in fixture,
            "activate_learning_trust(" in fixture,
            "decision_signing_payload_v2(" in fixture,
            "writer.append_decision(" in fixture,
            "drop(writer);" in fixture,
            "append_qualification" not in fixture,
            "LedgerEvent::Decision(" not in fixture,
            "source_record_digests: vec![source_event_digest]" in fixture,
            ".event_digest;" in fixture,
        ]
    )


class BazelLegacyLedgerQualificationTests(unittest.TestCase):
    def setUp(self):
        self.defs = (ROOT / "defs.bzl").read_text(encoding="utf-8")
        self.agentd = (ROOT / "codex-rs/hepta-agentd/BUILD.bazel").read_text(
            encoding="utf-8"
        )
        self.ledger = (ROOT / "codex-rs/hepta-learning-ledger/BUILD.bazel").read_text(
            encoding="utf-8"
        )
        self.fixture = (
            ROOT / "codex-rs/hepta-agentd/tests/plasticity_process_e2e.rs"
        ).read_text(encoding="utf-8")

    def check(self, *, defs=None, agentd=None, ledger=None, fixture=None):
        return qualifying_wiring(
            self.defs if defs is None else defs,
            self.agentd if agentd is None else agentd,
            self.ledger if ledger is None else ledger,
            self.fixture if fixture is None else fixture,
        )

    def test_product_fixture_uses_signed_witnessed_ledger(self):
        self.assertTrue(self.check())

    def test_global_dependency_replacement_is_rejected(self):
        altered = self.defs.replace(
            "integration_test_dependency_replacements.get(test_name, {})",
            'integration_test_dependency_replacements.get("hepta-agentd-plasticity_process_e2e-test", {})',
        )
        self.assertNotEqual(altered, self.defs)
        self.assertFalse(self.check(defs=altered))

    def test_test_only_qualification_retarget_is_rejected(self):
        altered = self.agentd.replace(
            '"hepta-agentd-generation_neuron_calibration-test": {',
            '"hepta-agentd-terminal_cell_owner-test": {',
            1,
        )
        self.assertNotEqual(altered, self.agentd)
        self.assertFalse(self.check(agentd=altered))

    def test_unmapped_default_test_dependency_is_required(self):
        altered = self.defs.replace(
            "deps = test_deps,",
            "deps = all_crate_deps(normal = True, normal_dev = True) + maybe_deps + deps_extra,",
        )
        self.assertNotEqual(altered, self.defs)
        self.assertFalse(self.check(defs=altered))

    def test_non_testonly_qualification_target_is_rejected(self):
        altered = self.ledger.replace("testonly = True", "testonly = False")
        self.assertNotEqual(altered, self.ledger)
        self.assertFalse(self.check(ledger=altered))

    def test_legacy_test_dependency_reintroduced_is_rejected(self):
        # The generation harness needs the worker's qualification type closure.
        # Retargeting it to the legacy ledger library remains forbidden.
        altered = self.agentd.replace(WORKER_TEST_LABEL, LEDGER_TEST_LABEL, 1)
        self.assertNotEqual(altered, self.agentd)
        self.assertFalse(self.check(agentd=altered))

    def test_unsigned_raw_fixture_write_is_rejected(self):
        altered = self.fixture.replace(
            "writer.append_decision(", "ledger.append_qualification("
        )
        self.assertNotEqual(altered, self.fixture)
        self.assertFalse(self.check(fixture=altered))

    def test_missing_independent_witness_is_rejected(self):
        altered = self.fixture.replace(
            "LedgerWitnessStore::create(", "FixtureLedger::create("
        )
        self.assertFalse(self.check(fixture=altered))

    def test_missing_root_authenticated_trust_is_rejected(self):
        altered = self.fixture.replace(
            "activate_learning_trust(", "local_unverified_trust("
        )
        self.assertFalse(self.check(fixture=altered))

    def test_chain_head_misused_as_source_event_is_rejected(self):
        altered = self.fixture.replace(
            "source_record_digests: vec![source_event_digest]",
            "source_record_digests: vec![ledger_head]",
        )
        self.assertFalse(self.check(fixture=altered))

    def test_missing_writer_release_before_child_is_rejected(self):
        altered = self.fixture.replace("drop(writer);", "drop(ledger);")
        self.assertFalse(self.check(fixture=altered))


if __name__ == "__main__":
    unittest.main()
