"""Closed-world marker files participate in complete source identity checks."""

import unittest

import test_hepta_implementation_maps as fixtures


class ClosedWorldEvidenceIdentityTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SourceIdentityTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.subject = fixtures.maps

    def test_untracked_writer_marker_is_rejected(self):
        path = "external/writer.rs"
        row = self.fixture.rows["alpha"]
        row.update(
            productionWriterState="owner_service_composed",
            productionWriterBindingPolicy="closed_world",
            productionWriterBindings=[
                {"sourcePath": path, "mustContain": "registered_binding"}
            ],
        )
        self.fixture.change_maps()
        self.fixture.write(path, "fn registered_binding() {}\n")
        self.subject.validate_closed_world_bindings(row)
        self.assertEqual(
            self.fixture.git("status", "--porcelain=v1", "--untracked-files=no"), ""
        )
        with self.assertRaisesRegex(SystemExit, "untracked or invalid source/evidence"):
            self.fixture.verify()

    def test_committed_writer_marker_drift_is_rejected(self):
        path = "external/writer.rs"
        self.fixture.write(path, "fn registered_binding() {}\n")
        row = self.fixture.rows["alpha"]
        row["sourceBase"] = self.fixture.commit("external writer source")
        row.update(
            productionWriterState="owner_service_composed",
            productionWriterBindingPolicy="closed_world",
            productionWriterBindings=[
                {"sourcePath": path, "mustContain": "registered_binding"}
            ],
        )
        self.fixture.change_maps()
        self.fixture.verify()

        self.fixture.write(path, "fn registered_binding() { let revision = 2; }\n")
        self.fixture.commit("change writer with marker preserved")
        self.subject.validate_closed_world_bindings(row)
        with self.assertRaisesRegex(SystemExit, "mapped source/evidence changed"):
            self.fixture.verify()

    def test_committed_caller_marker_drift_is_rejected(self):
        path = "external/caller.rs"
        self.fixture.write(path, "fn registered_binding() {}\n")
        row = self.fixture.rows["alpha"]
        row["sourceBase"] = self.fixture.commit("external caller marker source")
        row.update(
            productCallerState="compiled_adapter_not_activated",
            productCallerBindingPolicy="closed_world",
            productCallerBindings=[
                {"callerPath": path, "mustContain": "registered_binding"}
            ],
            productCallers=[{"sourcePath": "host/caller.rs", "nativeSymbol": "caller"}],
        )
        row["sourceObjects"] = self.subject.current_source_objects(row)
        self.fixture.change_maps()
        self.fixture.verify()

        self.fixture.write(path, "fn registered_binding() { let revision = 2; }\n")
        self.fixture.commit("change caller marker with marker preserved")
        self.subject.validate_closed_world_bindings(row)
        with self.assertRaisesRegex(SystemExit, "mapped source/evidence changed"):
            self.fixture.verify()


if __name__ == "__main__":
    unittest.main()
