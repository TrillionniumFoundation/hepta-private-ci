"""Finite IO-control tests only: synthetic ASCII tokens, fsync faults, clocks.
No scientific input, Fraction, optimizer, graph, F32 arithmetic, or model import.
All fixture directories are create-only and retained, including failed tails.
"""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/"source"
ACTUAL = None
RESULTS = []
LOADED = []

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    LOADED.append({"name":name,"file":str(path),"sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    return value

def package(name, directory):
    value = types.ModuleType(name)
    value.__path__ = [str(directory)]
    sys.modules[name] = value

package("fixture_io", SOURCE)
C = module("fixture_control", SOURCE/"control.py")
D = module("fixture_io.evidence_decode", SOURCE/"evidence_decode.py")
B = module("fixture_io.durability_batch", SOURCE/"durability_batch.py")
E = module("fixture_io.evidence_codec", SOURCE/"evidence_codec.py")
M = module("fixture_io.phase_metrics", SOURCE/"phase_metrics.py")
package("fixture_old_io", ROOT/"basis/record_flush")
OD = module("fixture_old_io.evidence_decode", ROOT/"basis/record_flush/evidence_decode.py")
OE = module("fixture_old_io.evidence_codec", ROOT/"basis/record_flush/evidence_codec.py")

LONG = "fixture-exact-string-"*10

class Recorder:
    def __init__(self, fail=None):
        self.events = []
        self.fail = fail
    def run_io(self, kind, operation, *args, **kwargs):
        path = None
        if args and type(args[0]) is int and kind.endswith(("write","fsync")):
            try:
                path = os.readlink("/proc/self/fd/"+str(args[0]))
            except OSError:
                path = None
        self.events.append({"kind":kind,"path":path})
        if self.fail is not None:
            result = self.fail(kind, operation, args, kwargs, path)
            if result is not None:
                return result
        return operation(*args, **kwargs)
    def snapshot(self):
        return {"schema":"fixture-only-observer","events":len(self.events)}

def restore_files(directory):
    tokens = {}
    for path in sorted(directory.glob("TOKENS_*.private.jsonl")):
        for raw in path.read_bytes().splitlines(keepends=True):
            value = D.parse(raw)
            tokens[value["id"]] = D.decode_object(raw, value["id"])
    journal = []
    for path in sorted(directory.glob("JOURNAL_*.private.jsonl")):
        journal.extend(D.restore(line, tokens.__getitem__)
                       for line in path.read_bytes().splitlines(keepends=True))
    named = {path.name:D.restore(path.read_bytes(), tokens.__getitem__)
             for path in directory.glob("NAMED_*.json")}
    return journal, named

class ControlTests(unittest.TestCase):
    def setUp(self):
        self.root = ACTUAL/self._testMethodName
        self.root.mkdir(mode=0o700)
        self.observer = Recorder()
        self.evidence = None
        self.settings = {}
    def tearDown(self):
        if self.evidence is not None and not self.evidence.closed:
            self.evidence._abort_handles()
        for key, value in self.settings.items():
            C.RESOURCE[key] = value
    def evidence_at(self, sub=None, observer=None):
        root = self.root
        if sub is not None:
            root = root/sub
            root.mkdir(mode=0o700)
        result = E.DurableTokenEvidence(C, root, C.json_bytes,
                                      self.observer if observer is None else observer)
        self.evidence = result
        return result
    def limit(self, key, value):
        self.settings[key] = C.RESOURCE[key]
        C.RESOURCE[key] = value
    def kinds(self):
        return [row["kind"] for row in self.observer.events]
    def assert_poisoned(self, evidence):
        self.assertTrue(evidence.poisoned)
        before = len(self.observer.events)
        with self.assertRaises(RuntimeError):
            evidence.close()
        self.assertEqual(before, len(self.observer.events))
        self.assertIsNone(evidence.object_fd)
        self.assertIsNone(evidence.base.inner.fd)

    def test01_visible_before_commit_full_readback(self):
        e = self.evidence_at()
        e.emit("FIRST", {"text":LONG})
        e.emit("SECOND", {"text":LONG})
        self.assertEqual(e.base.ordinal, 2)
        self.assertEqual(e.committed_journal_frontier, 0)
        self.assertEqual(e.committed_token_frontier, 0)
        self.assertEqual(e.counts["references_verified"], 2)
        self.assertEqual(e.base.record_readbacks, 2)
        self.assertNotIn("token_fsync", self.kinds())
        self.assertNotIn("journal_fsync", self.kinds())
        self.assertNotIn("journal_close_fsync", self.kinds())
        summary = e.close()
        self.assertEqual(e.committed_journal_frontier, 2)
        self.assertEqual(e.committed_token_frontier, 1)
        self.assertEqual(self.kinds().count("token_fsync"), 1)
        self.assertEqual(self.kinds().count("journal_close_fsync"), 1)
        self.assertTrue(summary["lossless_codec"]["all_complete_records_committed_before_success"])
        rows, unused = restore_files(self.root)
        self.assertEqual([D.parse(row)["payload"]["text"] for row in rows], [LONG,LONG])

    def test02_original_logical_bytes_equal(self):
        oldroot, newroot = self.root/"old", self.root/"new"
        oldroot.mkdir(); newroot.mkdir()
        old = OE.DurableTokenEvidence(C, oldroot, C.json_bytes, None)
        new = E.DurableTokenEvidence(C, newroot, C.json_bytes, None)
        self.evidence = new
        saved = B.time.monotonic_ns
        B.time.monotonic_ns = lambda: 1234567
        try:
            for e in (old,new):
                e.emit("A", {"text":LONG, "counter":1})
                e.emit("B", {"text":LONG, "counter":2})
                e.save("NAMED_VALUE.json", {"exact":LONG,"plain":"ok"})
                e.save_bytes("payload.raw", b"\x00\x80\x01\xff")
                e.close()
        finally:
            B.time.monotonic_ns = saved
        self.assertEqual(restore_files(oldroot), restore_files(newroot))
        self.assertEqual((oldroot/"payload.raw").read_bytes(), (newroot/"payload.raw").read_bytes())

    def test03_data_precedes_marker(self):
        e = self.evidence_at()
        e.emit("X", {"text":LONG})
        e.commit_barrier("DIRECT_acceptance")
        events = self.observer.events
        token = next(i for i,x in enumerate(events) if x["kind"] == "token_fsync")
        journal = next(i for i,x in enumerate(events) if x["kind"] == "journal_close_fsync")
        directory = next(i for i,x in enumerate(events) if x["kind"] == "batch_directory_fsync")
        marker = next(i for i,x in enumerate(events) if x["kind"] == "named_write"
                      and x["path"].endswith("CHECKPOINT_001.private.json"))
        self.assertLess(token,journal);self.assertLess(journal,directory);self.assertLess(directory,marker)
        self.assertEqual(e.checkpoint_ordinal,1)
        e.close()

    def test04_128_complete_call_threshold(self):
        e = self.evidence_at()
        for index in range(128):
            e.emit("FIXTURE", {"index":index,"text":LONG})
        self.assertEqual(e.checkpoint_ordinal,1)
        self.assertEqual(e.committed_journal_frontier,128)
        for index in range(2):
            e.emit("TAIL", {"index":index,"text":LONG})
        self.assertEqual(e.base.ordinal,130)
        self.assertEqual(e.committed_journal_frontier,128)
        e.close()
        self.assertEqual(e.committed_journal_frontier,130)

    def test05_projection_checkpoint_is_file_not_step(self):
        e = self.evidence_at()
        e.save("BP_PROJECTION_008.private.json", {"fixture_string":LONG})
        marker = D.parse((self.root/"CHECKPOINT_001.private.json").read_bytes())
        self.assertEqual(marker["after_projection_file_step"],8)
        self.assertTrue(marker["projection_file_is_not_full_BP_step_completion"])
        e.close()

    def test06_token_rollover_preserves_full_objects(self):
        e = self.evidence_at()
        old = E.CHUNK_TARGET
        E.CHUNK_TARGET = 128
        try:
            e.emit("A", {"text":LONG})
            e.emit("B", {"text":LONG+"other"})
            self.assertEqual(len(e.pending_objects),2)
            e.commit_barrier("shared_acceptance")
            self.assertEqual(e.committed_token_frontier,2)
            self.assertEqual(e.counts["object_flush_returns"],2)
            e.close()
        finally:
            E.CHUNK_TARGET = old
        self.assertEqual(len(restore_files(self.root)[0]),2)

    def test07_token_fsync_failure_no_commit(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        def fault(kind, op, args, kwargs, path):
            if kind == "token_fsync":
                raise OSError("FIXTURE_TOKEN_SYNC")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertEqual(e.committed_token_frontier,0)
        self.assertFalse(list(self.root.glob("CHECKPOINT_*")))
        self.assert_poisoned(e)

    def test08_journal_fsync_failure_no_marker(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        def fault(kind, op, args, kwargs, path):
            if kind == "journal_close_fsync":
                raise OSError("FIXTURE_JOURNAL_SYNC")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertFalse(list(self.root.glob("CHECKPOINT_*")))
        self.assert_poisoned(e)

    def test09_data_directory_failure_no_marker(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        def fault(kind, op, args, kwargs, path):
            if kind == "batch_directory_fsync":
                raise OSError("FIXTURE_DATA_DIRECTORY")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertFalse(list(self.root.glob("CHECKPOINT_*")))
        self.assert_poisoned(e)

    def test10_marker_fsync_failure_not_acknowledged(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        def fault(kind, op, args, kwargs, path):
            if kind == "named_fsync" and path.endswith("CHECKPOINT_001.private.json"):
                raise OSError("FIXTURE_MARKER_SYNC")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertEqual(e.fsynced_token_frontier,1)
        self.assertEqual(e.committed_token_frontier,0)
        self.assertEqual(e.checkpoint_ordinal,0)
        self.assertTrue((self.root/"CHECKPOINT_001.private.json").is_file())
        self.assert_poisoned(e)

    def test11_marker_directory_failure_not_acknowledged(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        def fault(kind, op, args, kwargs, path):
            if kind == "named_dir_fsync":
                raise OSError("FIXTURE_MARKER_DIRECTORY")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertEqual(e.committed_journal_frontier,0)
        self.assertEqual(e.checkpoint_ordinal,0)
        self.assert_poisoned(e)

    def test12_partial_journal_tail_keeps_previous_marker(self):
        e = self.evidence_at()
        e.emit("FIRST", {"text":LONG})
        e.commit_barrier("DIRECT_acceptance")
        checkpoint = (self.root/"CHECKPOINT_001.private.json").read_bytes()
        charged = e.base.bytes
        def fault(kind, op, args, kwargs, path):
            if kind == "journal_write":
                os.write(args[0], bytes(args[1])[:7])
                raise OSError("FIXTURE_PARTIAL_WRITE")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.emit("PARTIAL", {"text":LONG})
        self.assertEqual((self.root/"CHECKPOINT_001.private.json").read_bytes(),checkpoint)
        self.assertEqual((self.root/"JOURNAL_002.private.jsonl").stat().st_size,7)
        self.assertGreater(e.base.bytes-charged,7)
        self.assertEqual(e.committed_journal_frontier,1)
        before_report = list(self.observer.events)
        report = e.failure_state()
        self.assertEqual(report["committed_journal_frontier"],1)
        self.assertEqual(report["journal_records_complete"],1)
        self.assertEqual(report["latest_returned_commit"]["name"],"CHECKPOINT_001.private.json")
        self.assertFalse(report["authoritative_success"])
        self.assertTrue(report["uncommitted_or_partial_tail_must_be_preserved"])
        self.assertEqual(before_report,self.observer.events)
        self.assert_poisoned(e)

    def test13_mutated_token_rejected(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        path = self.root/e.object_name
        with path.open("r+b") as stream:
            stream.seek(1);stream.write(b"X")
        with self.assertRaises(ValueError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertFalse(list(self.root.glob("CHECKPOINT_*")))
        self.assert_poisoned(e)

    def test14_unknown_file_rejected(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        (self.root/"UNBOUND.bin").write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            e.commit_barrier("DIRECT_acceptance")
        self.assertNotIn("token_fsync",self.kinds())
        self.assert_poisoned(e)

    def test15_budget_reserved_before_any_write(self):
        e = self.evidence_at()
        self.limit("science_total_bytes",0)
        with self.assertRaises(C.EvidenceLimit):
            e.emit("TOO_LARGE", {"text":LONG})
        self.assertEqual(e.base.bytes,0)
        self.assertFalse(list(self.root.iterdir()))
        self.assert_poisoned(e)

    def test16_named_files_still_eager_and_exact(self):
        e = self.evidence_at()
        e.save_bytes("literal.raw",b"unaltered original format")
        self.assertIn("named_fsync",self.kinds())
        self.assertIn("named_dir_fsync",self.kinds())
        self.assertIn("named_readback",self.kinds())
        self.assertEqual((self.root/"literal.raw").read_bytes(),b"unaltered original format")
        self.assertEqual(e.committed_logical_calls,0)
        e.close()

    def test17_no_infinite_recommit_after_failure(self):
        e = self.evidence_at()
        e.emit("A", {"text":LONG})
        def fault(kind, op, args, kwargs, path):
            if kind == "token_fsync":
                raise OSError("FIXTURE_ONCE")
        self.observer.fail = fault
        with self.assertRaises(OSError):
            e.commit_barrier("DIRECT_acceptance")
        before = list(self.observer.events)
        with self.assertRaises(ValueError):
            e.emit("RETRY_FORBIDDEN", {"text":LONG})
        self.assertEqual(before,self.observer.events)
        self.assert_poisoned(e)

    def test18_clock_brackets_do_not_clamp_CPU(self):
        stats = M._blank()
        stats["attempts"] = 1
        m = M.PhaseMetrics()
        sample_start = (100,100,(0,0,0,0),250)
        sample_stop = (300,350,(1,0,0,0),600)
        result = m._finish(stats,sample_start,sample_stop,True)
        self.assertEqual(result["wall_ns"],200)
        self.assertEqual(result["cpu_ns"],250)
        self.assertEqual(result["cpu_sample_wall_lower_ns"],50)
        self.assertEqual(result["cpu_sample_wall_upper_ns"],500)
        self.assertEqual(stats["cpu_exceeds_nominal_wall_count"],1)

class Result(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        RESULTS.append({"case":test._testMethodName,"passed":True})
    def addError(self, test, err):
        super().addError(test,err)
        RESULTS.append({"case":test._testMethodName,"passed":False,"kind":"error"})
    def addFailure(self, test, err):
        super().addFailure(test,err)
        RESULTS.append({"case":test._testMethodName,"passed":False,"kind":"assertion"})

def main():
    global ACTUAL
    if len(sys.argv) != 2:
        raise SystemExit("EXACT_CREATE_ONLY_UNIT_OUTPUT_ARGUMENT")
    ACTUAL = Path(sys.argv[1]).absolute()
    ACTUAL.mkdir(mode=0o700,parents=False,exist_ok=False)
    result = unittest.TextTestRunner(resultclass=Result,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ControlTests))
    record = {"schema":"hepta.same12.batch-commit.io-unit-result.v1",
              "success":result.wasSuccessful(),"cases":RESULTS,"tests_run":result.testsRun,
              "loaded_io_sources":LOADED,
              "synthetic_file_bytes_only":True,"scientific_input_reads":0,
              "optimizer_calls":0,"model_calls":0,"Fraction_calls":0,
              "H_calls":0,"scientific_execution_admitted":False}
    raw = C.json_bytes(record)
    C.create(ACTUAL/"UNIT_RESULT.json",raw,maximum=65536)
    print(json.dumps({"success":record["success"],"tests_run":result.testsRun,
                      "result":C.digest(raw),"output":str(ACTUAL)},sort_keys=True))
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    raise SystemExit(main())
