"""Real reference child processes against retained actual first-batch inputs."""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

from .native_renewal import durable_json, exception_record
from .process_pool import ProcessPool
from .process_wire import WireError

ARCHIVE_SHA = "e064d3b7498271350920fef1d8dadc8add9831a1b54431b42d58bf389dfbfb1a"
EVENT_SHA = "4a6f285c31c9732cdb214737c8487e9becc4339f35380bf271c8fdfa2c4b383a"
PREFIX = "registered-continuation-v1/runs/01_integer_reference_atomic_batch/"


def first_batch():
    source=os.environ.get("HEPTA_PROCESS_REFERENCE_ARCHIVE")
    if not source:
        raise RuntimeError("HEPTA_PROCESS_REFERENCE_ARCHIVE must bind the retained real batch reference")
    with Path(source).open("rb") as handle:
        raw=handle.read(6898702+1)
    if len(raw)!=6898702 or hashlib.sha256(raw).hexdigest()!=ARCHIVE_SHA:
        raise RuntimeError("reference archive binding")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        events=archive.read(PREFIX+"EVENTS.jsonl")
    if len(events)!=5233401 or hashlib.sha256(events).hexdigest()!=EVENT_SHA:
        raise RuntimeError("reference event binding")
    requests,returns=[],[]
    for line in events.splitlines():
        record=json.loads(line)
        if record["kind"]=="worker_request":
            requests.append(record["data"])
        elif record["kind"]=="worker_returned":
            returns.append(record["data"]["returned"])
        if len(requests)==len(returns)==2:
            break
    if len(requests)!=2 or [item["slot"] for item in requests]!=[0,1]:
        raise RuntimeError("actual first two local requests")
    return requests,tuple(tuple(value) for value in returns)


class ProcessPoolTests(unittest.TestCase):
    def setUp(self):
        self.temporary=None
        target=os.environ.get("HEPTA_PROCESS_POOL_CASES")
        if target:
            self.directory=Path(target)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary=tempfile.TemporaryDirectory()
            self.directory=Path(self.temporary.name)
        requests,self.expected=first_batch()
        self.owner,self.contract="c"*32,"f"*64
        self.payloads=[]
        for request in requests:
            location=dict(request["location"],owner=self.owner)
            self.payloads.append(dict(state=request["state"],coefficients=request["coefficients"],location=location))
        self.payloads=tuple(self.payloads)
        self.pool=None
        self.evidence=dict(scope="real IPC reference processes; fixture owner/execution identifiers",
            original_reference_archive_sha256=ARCHIVE_SHA,original_reference_event_sha256=EVENT_SHA,
            old_reference_rerun=False,native_FFI_calls=0,initial_reference_work_target=None)

    def tearDown(self):
        if self.pool is not None:
            if not self.pool.closed:
                self.pool.abort()
            report=self.pool.final_report
            self.evidence["pool_report"]=report
            workers=[item["actual_worker_result"] for item in report["worker_processes"]]
            self.evidence["actual_reference_pair_evaluations"]=sum(
                item["reference_pair_evaluations"] for item in workers if item is not None)
            self.evidence["missing_worker_results"]=sum(item is None for item in workers)
        durable_json(self.directory/"CASE.json",self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def open_pool(self,fault="none"):
        self.pool=ProcessPool(self.directory/"pool","integer_reference",max_tasks=1,fault=fault)
        boots=self.pool.start(self.owner,self.contract)
        self.assertNotEqual(boots[0]["pid"],boots[1]["pid"])
        self.assertTrue(all(item["native_return_prefix"] is None for item in boots))
        return self.pool

    def test_two_real_processes_match_original_local_values(self):
        self.evidence["initial_reference_work_target"]=2
        pool=self.open_pool()
        returned=pool.batch(self.payloads)
        self.assertEqual(returned,self.expected)
        report=pool.close()
        self.assertEqual(report["fully_returned_batches"],1)
        self.assertFalse(report["cleanup_errors"])
        self.assertTrue(all(item["returncode"]==0 for item in report["worker_processes"]))
        self.assertEqual([item["actual_worker_result"]["reference_pair_evaluations"]
                          for item in report["worker_processes"]],[1,1])
        self.evidence["returned"]=returned
        self.evidence["natural_reference_overlap_ns"]=pool.batches[0]["overlap_ns"]
        self.evidence["reference_overlap_is_not_native_observation"]=True

    def check_fault(self,name,message):
        self.evidence["initial_reference_work_target"]=1
        pool=self.open_pool(name)
        with self.assertRaisesRegex(WireError,message) as caught:
            pool.batch(self.payloads)
        self.evidence["expected_refusal"]=exception_record(caught.exception)
        self.assertTrue(pool.failed)
        self.assertTrue(pool.closed)
        report=pool.final_report
        self.assertEqual(report["fully_returned_batches"],0)
        self.assertFalse(report["cleanup_errors"])
        self.assertTrue(all(item["returncode"]==0 for item in report["worker_processes"]))
        workers=[item["actual_worker_result"] for item in report["worker_processes"]]
        self.assertEqual([item["reference_pair_evaluations"] for item in workers],[1,0])
        self.assertEqual(workers[0]["reason"],"aborted")
        self.assertEqual(workers[1]["reason"],"injected_"+name)
        self.assertTrue(all(item["native_return_prefix"] is None for item in workers))

    def test_missing_response_keeps_real_first_return(self):
        self.check_fault("missing","process_EOF_before_response")

    def test_duplicate_identity_does_not_fill_second_slot(self):
        self.check_fault("duplicate","process_envelope_identity")

    def test_actual_withheld_response_reaches_timeout_without_sleep(self):
        self.check_fault("timeout","process_response_timeout")


if __name__=="__main__":
    unittest.main()
