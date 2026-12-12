import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from control_engineering_v2.status_projection import (
    status_projection,
    prepare_projection,
    verify_projection,
    api_compatibility_projection,
)


class StatusProjectionTests(unittest.TestCase):
    def test_projection_keeps_every_external_and_authority_gate_false(self):
        value = status_projection(
            {
                "sourceRootPresent": True,
                "productCallerState": "defined",
                "productionWriterState": "defined",
                "observedAtHead": {"commit": "a" * 40, "tree": "b" * 40},
                "sourceObjects": [],
                "claimBoundary": {
                    "nativeSourceMappingComplete": True,
                    "productionImplementation": True,
                    "productExecutionProved": True,
                    "independentAcceptance": True,
                    "activation": True,
                    "release": True,
                },
            }
        )
        self.assertFalse(value["productionImplementation"])
        self.assertFalse(value["claimBoundary"]["independentAcceptance"])
        self.assertFalse(value["claimBoundary"]["activation"])
        self.assertFalse(value["claimBoundary"]["release"])
        self.assertFalse(any(value["externalProductionGates"].values()))
        self.assertFalse(value["runtimeAuthority"])
        self.assertFalse(value["releaseAuthority"])

    def test_source_root_requires_boolean_and_missing_root_does_not_claim_implementation(
        self,
    ):
        for source in ("false", 1, None):
            with (
                self.subTest(source=source),
                self.assertRaisesRegex(ValueError, "source root boolean"),
            ):
                status_projection(
                    {
                        "sourceRootPresent": source,
                        "claimBoundary": {},
                        "sourceObjects": [],
                    }
                )
        value = status_projection(
            {
                "sourceRootPresent": False,
                "claimBoundary": {"nativeSourceMappingComplete": True},
                "sourceObjects": [],
            }
        )
        self.assertEqual(value["canonicalState"], "source_root_missing")
        self.assertFalse(value["claimBoundary"]["nativeSourceMappingComplete"])
        self.assertFalse(value["repositoryQualificationEvidenceObserved"])
        self.assertFalse(
            value["repositoryQualificationGates"]["exactBlobObservationBound"]
        )

    def git(self, root, *args):
        return subprocess.run(
            ["git", "-C", str(root), *args], text=True, capture_output=True, check=True
        ).stdout.strip()

    def write(self, root, path, text):
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def test_projection_round_trip_uses_immutable_sources_with_optional_extensions(
        self,
    ):
        for with_extensions in (False, True):
            with (
                self.subTest(extensions=with_extensions),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                self.git(root, "init", "-q")
                self.git(root, "config", "user.name", "Projection")
                self.git(root, "config", "user.email", "projection@example.invalid")
                package = "tools/hepta-engineering-control/control_engineering_v2/"
                module = "docs/modules/control.engineering/"
                self.write(root, package + "__init__.py", '__all__ = ["x"]\n')
                self.write(root, package + "worker.py", "def x():\n    return 1\n")
                operation = {
                    "operation": "x",
                    "nativeSymbol": "x",
                    "sourcePath": package + "worker.py",
                    "state": "source_implemented",
                    "tests": [],
                }
                self.write(
                    root,
                    module + "IMPLEMENTATION_MAP.json",
                    json.dumps(
                        {
                            "module": "control.engineering",
                            "sourceRootPresent": True,
                            "productionImplementation": False,
                            "claimBoundary": {},
                            "operations": [operation],
                            "sourceObjects": [],
                            "productCallerState": "existing_exact_caller",
                            "repositoryControlledGaps": [
                                "existing factual pending evidence"
                            ],
                        }
                    ),
                )
                if with_extensions:
                    self.write(
                        root,
                        module + "EXTENSIONS.json",
                        json.dumps(
                            {
                                "operations": [
                                    {**operation, "operation": "extension_x"}
                                ],
                            }
                        ),
                    )
                self.git(root, "add", "-A")
                self.git(root, "commit", "-qm", "immutable source and mapping inputs")
                prepare_projection(root)
                result = verify_projection(root)
                self.assertEqual(result["operations"], 2 if with_extensions else 1)
                self.assertFalse(result["qualificationExecutionObserved"])
                mapped = json.loads(
                    (root / module / "IMPLEMENTATION_MAP.json").read_text()
                )
                self.assertEqual(mapped["productCallerState"], "existing_exact_caller")
                self.assertEqual(
                    mapped["repositoryControlledGaps"],
                    ["existing factual pending evidence"],
                )
                original_api = api_compatibility_projection(root)
                self.write(root, package + "__init__.py", '__all__ = ["uncommitted"]\n')
                self.assertEqual(api_compatibility_projection(root), original_api)
                self.write(root, package + "worker.py", "def x():\n    return 2\n")
                self.git(root, "add", package + "worker.py")
                self.git(root, "commit", "-qm", "advance immutable source")
                with self.assertRaisesRegex(ValueError, "source blob drift"):
                    verify_projection(root)

    def test_literal_exports_accumulate_extends_and_reject_dynamic_mutations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = "tools/hepta-engineering-control/control_engineering_v2/__init__.py"
            self.git(root, "init", "-q")
            self.git(root, "config", "user.name", "Projection")
            self.git(root, "config", "user.email", "projection@example.invalid")
            self.write(
                root,
                path,
                '__all__ = ["x"]\n__all__.extend(["Policy"])\n__all__.extend(["Checkpoint"])\n',
            )
            self.git(root, "add", "-A")
            self.git(root, "commit", "-qm", "literal export groups")
            self.assertEqual(
                api_compatibility_projection(root)["exports"],
                ["Checkpoint", "Policy", "x"],
            )
            variants = (
                'dynamic_names = ["y"]\n__all__ = ["x"]\n__all__.extend(dynamic_names)\n',
                '__all__ = ["x"]\n__all__.append("y")\n',
            )
            for text in variants:
                self.write(root, path, text)
                self.git(root, "add", path)
                self.git(root, "commit", "-qm", "unsupported dynamic export update")
                with self.assertRaisesRegex(
                    ValueError, "literal string list|dynamic __all__"
                ):
                    api_compatibility_projection(root)


if __name__ == "__main__":
    unittest.main()
