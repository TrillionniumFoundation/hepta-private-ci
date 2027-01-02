"""Two new fixed once-run integrations. No authoring-time scientific execution."""
import hashlib
import json
import os
from fractions import Fraction
from pathlib import Path
import unittest

from .producer_fixtures import make_artifacts, canonical
from .heat_producer_pipeline import produce_update, serialize_bundle
from .heat_reference_field_reader import verify_field_bytes


def save_read_bytes(relative, raw):
    root = Path(os.environ["PFT_HEAT_INTEGRATION_OUTPUT"])
    if not root.is_absolute() or not root.is_dir() or type(raw) is not bytes:
        raise ValueError("fixed absolute output directory and actual bytes required")
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("relative fixed output filename required")
    with path.open("xb") as handle:
        count = handle.write(raw)
        if count != len(raw):
            raise OSError("short scientific artifact write")
        handle.flush()
        os.fsync(handle.fileno())
    actual = path.read_bytes()
    if actual != raw:
        raise OSError("actual scientific readback differs from written bytes")
    return actual, {"path": relative, "written_bytes": count,
                    "read_bytes": len(actual), "fsync_performed": True,
                    "written_sha256": hashlib.sha256(raw).hexdigest(),
                    "read_sha256": hashlib.sha256(actual).hexdigest()}


def run_fixed_integration(backend):
    if backend not in ("exact_common_denominator", "downward_dyadic"):
        raise ValueError("two predeclared integration backends only")
    io_records, bundle, review = [], None, None
    try:
        original = make_artifacts(backend=backend)
        task = json.loads(original[0])
        task["operation_id"] = "root-first-integration-v1-" + backend
        # This is a separate, predeclared fixture, not a retry or a changed
        # producer test. The reader's rational logs have their own wider cap.
        task["limits"]["gate_temporary_bits"] = 8192
        raw = (canonical(task),) + original[1:]
        names = ("task", "parent", "dataset", "gates")
        saved = []
        for name, payload in zip(names, raw):
            observed, entry = save_read_bytes(backend + "_" + name + ".json", payload)
            io_records.append(entry)
            saved.append(observed)
        bundle = produce_update(*saved)
        count_bytes = bundle["count_artifact_utf8"].encode("utf-8")
        candidate_bytes = bundle["candidate_artifact_utf8"].encode("utf-8")
        count_actual, entry = save_read_bytes(backend + "_counts.json", count_bytes)
        io_records.append(entry)
        candidate_actual, entry = save_read_bytes(backend + "_candidate.json", candidate_bytes)
        io_records.append(entry)
        bundle_actual, entry = save_read_bytes(backend + "_producer_bundle.json",
                                               serialize_bundle(bundle))
        io_records.append(entry)
        review = verify_field_bytes(*saved, count_actual, candidate_actual, log_terms=32)
        return {"backend": backend, "producer": bundle, "reader": review,
                "actual_candidate_bytes": candidate_actual,
                "actual_count_bytes": count_actual, "actual_bundle_bytes": bundle_actual,
                "io_log": tuple(io_records), "scientific_execution_repeated": False,
                "physical_gaussian_origin_verified": False}
    except BaseException as exc:
        exc.integration_progress = {"backend": backend, "io_log": tuple(io_records),
                                    "completed_producer_bundle": bundle,
                                    "completed_reader_result": review}
        raise


class RootHeatIntegrationTests(unittest.TestCase):
    def check_case(self, backend):
        result = run_fixed_integration(backend)
        producer, reader = result["producer"], result["reader"]
        self.assertEqual(json.loads(result["actual_candidate_bytes"])["readout"],
                         [["3", "13"], ["7", "9"]])
        self.assertEqual(reader["count_review"]["count_numerators"], ((12, 52), (28, 36)))
        self.assertTrue(reader["count_review"]["actual_count_recomposition_verified"])
        self.assertEqual((reader["reference_gap"]["lower"], reader["reference_gap"]["upper"]),
                         (Fraction(11, 64), Fraction(11, 64)))
        self.assertTrue(reader["reference_update_accepted"])
        self.assertGreater(reader["reference_nll_gain"]["lower"], 0)
        self.assertEqual(reader["all_domain_retention_lower"], Fraction(1, 4))
        self.assertEqual(reader["reference_selected_bytes"], result["actual_candidate_bytes"])
        self.assertEqual(reader["ideal_scientific_state"], "inconclusive")
        self.assertFalse(reader["ideal_gaussian_source_verified"])
        self.assertFalse(reader["disk_readback_performed"])
        self.assertEqual(reader["economic_credit"], 0)
        self.assertFalse(producer["reference_precision_assessment"]["sufficient_inequalities_satisfied"])
        self.assertLessEqual(producer["aggregate_charged_core_units"],
                             producer["aggregate_core_unit_limit"])
        self.assertEqual(len(result["io_log"]), 7)

    def test_01_root_exact_actual_bytes_to_independent_reader(self):
        self.check_case("exact_common_denominator")

    def test_02_root_word_actual_bytes_to_independent_reader(self):
        self.check_case("downward_dyadic")
