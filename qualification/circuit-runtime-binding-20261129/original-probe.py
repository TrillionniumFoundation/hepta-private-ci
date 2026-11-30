"""Original e38 source accepts a legacy append after declared fixture bytes drift.

This control uses temporary installed-distribution metadata and the repository's
scripted provider. No neural forward, training update or user example is run.
"""

import importlib.metadata
import json
from pathlib import Path
import sys
from unittest.mock import patch

from cell_experiments import data, runtime_artifacts
from cell_experiments.online_v4.test_circuit_bundle_online import IncrementalBundleTests
from cell_experiments.online_v4 import circuit_bundle


case = IncrementalBundleTests()
case.setUp()
try:
    package = case.root / "runtime_fixture"
    metadata = case.root / "runtime_fixture-1.0.dist-info"
    package.mkdir()
    metadata.mkdir()
    source = package / "__init__.py"
    source.write_bytes(b"value = 1\n")
    (metadata / "METADATA").write_text("Name: runtime-fixture\nVersion: 1.0\n")
    (metadata / "RECORD").write_text(
        "runtime_fixture/__init__.py,,\n"
        "runtime_fixture-1.0.dist-info/METADATA,,\n"
        "runtime_fixture-1.0.dist-info/RECORD,,\n"
    )
    with patch.object(sys, "path", [str(case.root), *sys.path]):
        manifest = runtime_artifacts.snapshot(case.root, sorted([package.name, metadata.name]))
        runtime_artifacts.verify_installed(manifest, case.root, ("runtime-fixture",))
        first, retained = case.first()
        source.write_bytes(b"value = 2\n")
        unchanged_version = importlib.metadata.version("runtime-fixture") == "1.0"
        verifier_rejects = False
        try:
            runtime_artifacts.verify_installed(manifest, case.root, ("runtime-fixture",))
        except ValueError:
            verifier_rejects = True
        second = case.fit(case.records[1:], "second", router_update="append", **retained)
        result = {
            "source_commit": "e38ad835e161b5d1c93a2e17e969277c8c8ad5fb",
            "scope": "temporary_distribution_and_scripted_provider_no_neural_forward",
            "same_distribution_version": unchanged_version,
            "existing_artifact_verifier_detected_drift": verifier_rejects,
            "legacy_append_succeeded_without_runtime_inventory": "runtime_binding" not in second,
            "execution_binding_unchanged": first["router"]["plan"] == second["router"]["plan"],
            "scripted_generation_calls": len(case.provider.calls),
            "original_manifest_sha256": data.digest(manifest),
            "old_state_pinned": bool(retained["expected_state_digest"]),
            "scientific_qualification": False,
        }
        assert all(result[key] for key in (
            "same_distribution_version", "existing_artifact_verifier_detected_drift",
            "legacy_append_succeeded_without_runtime_inventory", "execution_binding_unchanged",
        ))
        print(json.dumps(result, indent=2, sort_keys=True))
finally:
    case.doCleanups()
