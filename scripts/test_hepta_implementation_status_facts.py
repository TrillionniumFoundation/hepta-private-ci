"""Exercise status relationships through the real Git-backed map verifier."""

import contextlib
import copy
import io
import unittest

import test_hepta_implementation_maps as fixtures


class ImplementationStatusFactsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SourceIdentityTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.subject = fixtures.maps

    def save_registry(self):
        self.fixture.write(
            "docs/modules/MODULES.json", {"modules": self.fixture.modules}
        )
        self.fixture.commit("update source status facts")

    def assert_rejected(self, message):
        for profile in ("development", "qualification"):
            with self.subTest(profile=profile):
                with self.assertRaisesRegex(SystemExit, message):
                    self.subject.verify(profile=profile)

    def test_source_coverage_can_precede_execution_qualification(self):
        self.fixture.modules[0]["production_implementation"] = True
        self.save_registry()
        before = copy.deepcopy(self.fixture.rows["alpha"])
        for profile in ("development", "qualification"):
            with (
                self.subTest(profile=profile),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.subject.verify(profile=profile)
        self.assertEqual(
            self.subject.load("docs/modules/alpha/IMPLEMENTATION_MAP.json"), before
        )
        with contextlib.redirect_stdout(io.StringIO()):
            self.subject.migrate(["alpha"])
        migrated = self.subject.load("docs/modules/alpha/IMPLEMENTATION_MAP.json")
        self.assertEqual(
            {
                "registry": self.subject.load("docs/modules/MODULES.json")["modules"][
                    0
                ]["production_implementation"],
                "map": migrated["productionImplementation"],
                "boundary": migrated["claimBoundary"]["productionImplementation"],
                "executed": migrated["claimBoundary"]["productExecutionProved"],
            },
            {"registry": True, "map": False, "boundary": False, "executed": False},
        )

    def test_partial_source_roots_count_as_present(self):
        module = copy.deepcopy(self.fixture.modules[0])
        module["rootBindings"].append({"path": "src/not_materialized"})
        generated = self.subject.map_for(
            module, self.fixture.anchor, {"alpha": "test-lane"}
        )
        migrated = self.subject.migrate_map(
            self.fixture.rows["alpha"],
            module,
            {"alpha": "test-lane"},
            self.fixture.anchor,
        )
        for label, row in (("generated", generated), ("migrated", migrated)):
            with self.subTest(map=label):
                self.assertEqual(
                    {
                        "map": row["sourceRootPresent"],
                        "boundary": row["claimBoundary"]["sourceRootPresent"],
                        "resolvedRoots": row["resolvedRoots"],
                    },
                    {"map": True, "boundary": True, "resolvedRoots": ["src/alpha"]},
                )

    def test_no_declared_roots_cannot_establish_source_presence(self):
        module = copy.deepcopy(self.fixture.modules[0])
        module.update(rootBindings=[], source_root_present=False)
        row = self.subject.map_for(module, self.fixture.anchor, {"alpha": "test-lane"})
        self.assertEqual(
            (row["sourceRootPresent"], row["claimBoundary"]["sourceRootPresent"]),
            (False, False),
        )

    def test_execution_claim_requires_registered_product_source_coverage(self):
        self.fixture.rows["alpha"]["productionImplementation"] = True
        self.fixture.change_maps()
        self.assert_rejected("execution claim requires registry")

    def test_source_location_fact_must_match_registry(self):
        self.fixture.rows["alpha"]["sourceRootPresent"] = False
        self.fixture.change_maps()
        self.assert_rejected("sourceRootPresent disagrees with module registry")

    def test_conflicting_boundary_fact_is_not_silently_rewritten_by_migration(self):
        original = copy.deepcopy(self.fixture.rows["alpha"])
        for boundary in ("claimBoundary", "completion"):
            for fact in ("sourceRootPresent", "productionImplementation"):
                with self.subTest(boundary=boundary, fact=fact):
                    row = copy.deepcopy(original)
                    row.setdefault(boundary, {})[fact] = not row[fact]
                    self.fixture.rows["alpha"] = row
                    self.fixture.change_maps()
                    message = rf"{boundary}\.{fact} disagrees with map status"
                    self.assert_rejected(message)
                    path = (
                        self.fixture.root / "docs/modules/alpha/IMPLEMENTATION_MAP.json"
                    )
                    before = path.read_bytes()
                    with self.assertRaisesRegex(ValueError, message):
                        self.subject.migrate(["alpha"])
                    self.assertEqual(path.read_bytes(), before)

    def test_registry_facts_are_required_booleans(self):
        for fact in ("source_root_present", "production_implementation"):
            for value in (None, 0, 1, "false"):
                with self.subTest(fact=fact, value=value):
                    original = self.fixture.modules[0].pop(fact)
                    if value is not None:
                        self.fixture.modules[0][fact] = value
                    self.save_registry()
                    self.assert_rejected(f"module registry {fact} must be boolean")
                    self.fixture.modules[0][fact] = original

    def test_registry_product_coverage_requires_a_source_root(self):
        self.fixture.modules[0].update(
            source_root_present=False, production_implementation=True
        )
        self.save_registry()
        self.assert_rejected(
            "registry production implementation requires a source root"
        )


if __name__ == "__main__":
    unittest.main()
