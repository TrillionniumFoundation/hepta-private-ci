"""Evidence integration: complete factors, durable prefixes and retained failures."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import scalable_evidence as evidence
from .native_renewal import QualificationError
from .qualify_edit_admission import IntegerReference
from .scalable_circuit import ScalableContract, identity_peers, routing_version
from .scalable_evidence import FactorEvidence, MeasuredWorker, ScaleJournal, encoded
from .scalable_probes import reference_probes, transfer


class EvidenceTests(unittest.TestCase):
    def test_full_factors_exact_point_and_create_only_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            log = ScaleJournal(output)
            contract = ScalableContract(8, "atomic_batch")
            book = FactorEvidence(log, contract)
            version = routing_version(contract, transfer(identity_peers(8), 0, 1))
            point = book.fixed_point(version)
            self.assertEqual(book.fixed_point(version), point)
            result = log.finish("scientific_checks_completed")
            raw = (output/"EVENTS.jsonl").read_bytes()
            self.assertTrue(result["complete"])
            self.assertEqual(result["durable_prefix_sha256"], hashlib.sha256(raw).hexdigest())
            records = [json.loads(line) for line in raw.splitlines()]
            versions = [item["data"] for item in records if item["kind"] == "routing_version"]
            self.assertEqual(versions[0]["fields"]["peers"], [list(row) for row in version.peers])
            points = [item["data"] for item in records if item["kind"] == "exact_fixed_point"]
            self.assertEqual(len(points), 1)
            self.assertEqual(tuple(F(x) for x in points[0]["point"]), point)
            self.assertEqual(points[0]["canonical_point_sha256"], hashlib.sha256(encoded(point)).hexdigest())
            with self.assertRaises(FileExistsError):
                ScaleJournal(output)
            self.assertEqual((output/"EVENTS.jsonl").read_bytes(), raw)

    def test_failed_fsync_has_no_durable_ack_and_no_success(self):
        with tempfile.TemporaryDirectory() as directory:
            log = ScaleJournal(Path(directory))
            with patch(__package__+".scalable_evidence.os.fsync", side_effect=OSError("injected_sync_failure")):
                with self.assertRaisesRegex(OSError, "injected_sync_failure"):
                    log.append("observed", {"returned": 123})
            self.assertTrue(log.failed)
            self.assertEqual(log.records, 0)
            with self.assertRaises(QualificationError):
                log.finish("scientific_checks_completed")
            self.assertTrue(log.closed)
            self.assertFalse(log.complete)

    def test_tampering_prevents_complete_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            log = ScaleJournal(Path(directory))
            log.append("observed", {"returned": 123})
            raw = log.path.read_bytes()
            with log.path.open("r+b") as handle:
                handle.write(raw.replace(b"123", b"124"))
            with self.assertRaises(QualificationError):
                log.finish("scientific_checks_completed")
            self.assertTrue(log.failed)
            self.assertFalse(log.complete)
            self.assertTrue(log.closed)

    def test_same_inode_growth_is_bounded_during_streaming_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            log = ScaleJournal(Path(directory))
            log.append("observed", {"returned": 123})
            original_fdopen = evidence.os.fdopen
            observed_reads = []

            class GrowingReader:
                def __init__(self, handle):
                    self.handle = handle
                    lines = log.path.read_bytes().splitlines(keepends=True)
                    self.sequence = len(lines)
                    self.previous = hashlib.sha256(lines[-1]).hexdigest()

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return self.handle.__exit__(*args)

                def fileno(self):
                    return self.handle.fileno()

                def readline(self, limit):
                    observed_reads.append(1)
                    if len(observed_reads) > 5:
                        raise AssertionError("reader did not enforce its frozen budget")
                    line = encoded(dict(sequence=self.sequence, previous_sha256=self.previous,
                                        kind="controlled_growth", data={}))
                    with log.path.open("ab") as handle:
                        handle.write(line)
                        handle.flush()
                    self.sequence += 1
                    self.previous = hashlib.sha256(line).hexdigest()
                    return self.handle.readline(limit)

            with patch.object(evidence.os, "fdopen",
                              side_effect=lambda fd, mode: GrowingReader(original_fdopen(fd, mode))):
                with self.assertRaisesRegex(QualificationError, "readback exceeded frozen bounds"):
                    log.finish("scientific_checks_completed")
            self.assertEqual(len(observed_reads), 3)
            self.assertTrue(log.failed)
            self.assertTrue(log.closed)
            self.assertFalse(log.complete)

    def test_capacity_refuses_backend_before_invocation(self):
        with tempfile.TemporaryDirectory() as directory:
            log = ScaleJournal(Path(directory))
            log.MAX_RECORD_BYTES = 64
            backend = IntegerReference()
            worker = MeasuredWorker(backend, 0, log)
            with self.assertRaises(QualificationError):
                worker.step((0, 0), (0, 0, 0, 0, 0), location={"cell": 0})
            self.assertEqual((backend.calls, worker.attempts, log.records), (0, 0, 0))
            self.assertTrue(log.failed)
            log.close()

    def test_reference_probes_keep_raw_partial_returns_and_poison_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            log = ScaleJournal(Path(directory))
            result = reference_probes(log, 32, "serial")
            self.assertEqual(result["aggregate_increment_words"], 2048)
            self.assertEqual(result["malformed_or_stale_refusals"], 9)
            self.assertEqual(result["native_calls"], 0)
            log.finish("scientific_checks_completed")
            records = [json.loads(line) for line in log.path.read_bytes().splitlines()]
            faults = [r["data"] for r in records if r["kind"] == "reference_fault_result"]
            partial = next(x for x in faults if x["mode"] == "partial_batch_exception")
            expected = dict(partial["before"], poisoned=True)
            self.assertEqual(partial["after"], expected)
            self.assertEqual([x["attempts"] for x in partial["costs"]["workers"]], [1, 1, 1, 0])
            self.assertEqual([x["returned"] for x in partial["costs"]["workers"]], [1, 1, 0, 0])
            raw_returns = [r for r in records if r["kind"] == "worker_returned"
                           and r["data"]["scope"] == "reference_fault:partial_batch_exception"]
            raw_raises = [r for r in records if r["kind"] == "worker_raised"
                          and r["data"]["scope"] == "reference_fault:partial_batch_exception"]
            self.assertEqual((len(raw_returns), len(raw_raises)), (2, 1))


if __name__ == "__main__":
    unittest.main()
