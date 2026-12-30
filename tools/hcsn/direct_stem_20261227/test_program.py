"""Independent numeric and byte-level checks of direct weight construction."""

import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from ..foundation_20261227.artifacts import ArtifactError, CheckpointReader, verify_checkpoint, write_checkpoint
from .program import DirectProgram, FAMILIES, dct_basis, probe_matrix


METRICS = {}


class DirectConstructionTests(unittest.TestCase):
    def test_basis_orthogonality_and_head_coordinates(self):
        errors = {}
        for width in (40, 64, 96):
            basis = dct_basis(width)
            error = float(np.max(np.abs(basis.T @ basis - np.eye(width))))
            self.assertLess(error, 2e-13)
            errors[str(width)] = error
        program = DirectProgram("smoke")
        by_name = {s.name: s for s in program.specs}
        spec = by_name["input_projection.weight"]
        projection = program.fill(spec, 0, spec.numel).reshape(spec.shape).astype(np.float64)
        probe_errors = {}
        for family in FAMILIES:
            spec = by_name["heads." + family + ".weight"]
            weights = program.fill(spec, 0, spec.numel).reshape(spec.shape).astype(np.float64)
            error = float(np.max(np.abs(weights @ projection - probe_matrix(family))))
            self.assertLess(error, 1e-7)
            probe_errors[family] = error
        METRICS["basis_orthogonality_abs_error"] = errors
        METRICS["assigned_f32_head_inverse_projection_abs_error"] = probe_errors

    def test_slices_match_whole_assignments_without_rng(self):
        numpy_rng_before = np.random.get_state()
        program = DirectProgram("smoke")
        nonzero = 0
        scalar_count = 0
        digests = {}
        for spec in program.specs:
            full = program.fill(spec, 0, spec.numel)
            slices = [program.fill(spec, start, min(137, spec.numel - start))
                      for start in range(0, spec.numel, 137)]
            self.assertEqual(full.dtype.str, "<f4")
            self.assertTrue(np.isfinite(full).all())
            np.testing.assert_array_equal(np.concatenate(slices), full)
            nonzero += int(np.count_nonzero(full))
            scalar_count += len(full)
            digests[spec.name] = hashlib.sha256(full.tobytes()).hexdigest()
        numpy_rng_after = np.random.get_state()
        self.assertEqual(numpy_rng_before[0], numpy_rng_after[0])
        np.testing.assert_array_equal(numpy_rng_before[1], numpy_rng_after[1])
        self.assertEqual(numpy_rng_before[2:], numpy_rng_after[2:])
        METRICS["smoke_assigned_scalars"] = scalar_count
        METRICS["smoke_nonzero_assigned_scalars"] = nonzero
        METRICS["smoke_parameter_payload_sha256"] = digests
        METRICS["numpy_rng_unchanged"] = True
        METRICS["all_smoke_slices_equal_whole_assignment"] = True

    def test_physical_checkpoint_roundtrip_and_independent_bound(self):
        program = DirectProgram("smoke")
        with tempfile.TemporaryDirectory(prefix="hcsn-direct-stem-test-") as temp:
            path = Path(temp) / "checkpoint"
            manifest = write_checkpoint(path, program.specs, program.fill,
                                        metadata=program.metadata(), max_chunk_bytes=4096)
            self.assertEqual(verify_checkpoint(path), manifest)
            with CheckpointReader(path, max_slice_scalars=8192) as reader:
                matrices = {}
                for spec in program.specs:
                    emitted = reader.read_slice(spec.name, 0, spec.numel)
                    np.testing.assert_array_equal(emitted, program.fill(spec, 0, spec.numel))
                    matrices[spec.name] = emitted.reshape(spec.shape).astype(np.float64)
                input_bound = float(np.abs(matrices["input_projection.weight"]).sum(1).max())
                hidden_bound = input_bound
                for layer in range(program.config.layers):
                    out = matrices[f"blocks.{layer}.out.weight"]
                    bias = matrices[f"blocks.{layer}.out.bias"]
                    hidden_bound += program.config.effective_residual_scale * float(
                        (3.75 * np.abs(out).sum(1) + np.abs(bias)).max())
                recorded = manifest["metadata"]["assigned_f32_rownorm_bound_before_execution_roundoff"]
                self.assertAlmostEqual(input_bound, recorded["input_max_row_l1"], places=14)
                self.assertAlmostEqual(hidden_bound, recorded["hidden_abs"], places=14)
                self.assertLess(hidden_bound, 8.)
                self.assertEqual(manifest["counts"]["buffer_scalars"], 0)
                self.assertEqual(manifest["counts"]["parameter_scalars"],
                                 sum(v.size for v in matrices.values()))
                self.assertEqual(manifest["counts"]["nonzero_parameter_scalars"],
                                 sum(int(np.count_nonzero(v)) for v in matrices.values()))
            METRICS["smoke_checkpoint_counts"] = manifest["counts"]
            METRICS["smoke_independent_stored_f32_hidden_bound"] = hidden_bound
            METRICS["smoke_manifest_sha256"] = hashlib.sha256((path / "manifest.json").read_bytes()).hexdigest()

    @unittest.skipUnless(importlib.util.find_spec("torch"), "Torch unavailable locally")
    def test_current_source_loads_and_legacy_source_checkpoint_is_rejected(self):
        from .consumer import load_direct_stem

        program = DirectProgram("smoke")
        metadata = program.metadata()
        legacy = copy.deepcopy(metadata)
        source = legacy["source"]
        source["normalized_sha256"]["model.py"] = source.pop("prior_normalized_model_sha256")
        source.pop("consumer_profile")
        source["normalization"] = "config.py unchanged; model.py only removes the future annotations import"
        # Keep all tensor bytes and the current compiler identity equal so the
        # old consumer-source declaration itself must cause rejection.
        with tempfile.TemporaryDirectory(prefix="hcsn-source-revision-test-") as temp:
            current_path, legacy_path = Path(temp) / "current", Path(temp) / "legacy"
            write_checkpoint(current_path, program.specs, program.fill,
                             metadata=metadata, max_chunk_bytes=4096)
            write_checkpoint(legacy_path, program.specs, program.fill,
                             metadata=legacy, max_chunk_bytes=4096)
            _, receipt = load_direct_stem(current_path)
            self.assertEqual(receipt["source"], metadata["source"])
            with self.assertRaisesRegex(ArtifactError, "source or typed contract mismatch"):
                load_direct_stem(legacy_path)


def run_qualification(output):
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(DirectConstructionTests)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    report = {
        "schema": "hepta.hcsn.direct-stem.construction-qualification.v1",
        "passed": result.wasSuccessful(), "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors),
        "metrics": METRICS, "test_output": stream.getvalue(),
        "scope": "Actual small Float32 tensor construction, physical serialization and independent numeric checks. "
                 "No full-scale execution or task-quality claim. Torch consumer tested separately.",
    }
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(stream.getvalue())
    return report


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2:
        raise SystemExit(0 if run_qualification(sys.argv[1])["passed"] else 1)
    unittest.main()
