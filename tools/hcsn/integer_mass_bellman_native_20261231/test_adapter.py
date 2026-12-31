"""Mechanical I/O and receipt tests only; no HIA or model query is executed."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from . import adapter, layout as L, raw, qualify_native as qualifier


def fixture(code=10):
    before = raw.pack_output(0xa5)
    after = before
    if code in (0,15):
        data = bytearray(before)
        raw.put32(data, L.OUT_COMMIT, int(code == 0))
        raw.put32(data, L.OUT_OVERFLOW, int(code == 15))
        after = bytes(data)
    payloads = [b"config", b"query", after]
    receipt = dict(artifact=dict(sha256=adapter.IMAGE["sha256"]), status="returned",
        termination_confirmed=True, values=[code], buffers=[
            dict(argument=i, kind=kind, byte_length=len(data), sha256=adapter.identity(data)["sha256"],
                artifact=dict(sha256=adapter.identity(data)["sha256"]))
            for i,(kind,data) in enumerate(zip(("readbuf","readbuf","mutbuf"),payloads))])
    return before, payloads, receipt


class FakeStore:
    def __init__(self, payloads):
        self.values = {adapter.identity(x)["sha256"]:x for x in payloads}
    def get(self, reference):
        return self.values[reference["sha256"]], {}


class FakeOwner:
    def __init__(self, receipt):
        self.receipt = receipt
        self.calls = 0
    def invoke(self, *args):
        self.calls += 1
        return copy.deepcopy(self.receipt)


class FakeService:
    def __init__(self, payloads):
        self.store = FakeStore(payloads)


def fake_native(path, code=10):
    before, payloads, receipt = fixture(code)
    native = adapter.NativeIntegerBellman.__new__(adapter.NativeIntegerBellman)
    native.workdir = Path(path)
    native.sequence = 0
    native.fenced = False
    native.protocol_sha256 = "d"*64
    native.owner = FakeOwner(receipt)
    native.service = FakeService(payloads)
    return native, before, payloads, receipt


class ContractTests(unittest.TestCase):
    def test_admission_rejection_is_atomic(self):
        for code in (10,11):
            before, payloads, receipt = fixture(code)
            self.assertEqual(adapter.validate_receipt(receipt,payloads,b"config",b"query",before),(code,before))
            payloads[2] = bytes(len(before))
            receipt["buffers"][2].update(byte_length=len(before), sha256=adapter.identity(payloads[2])["sha256"],
                artifact=dict(sha256=adapter.identity(payloads[2])["sha256"]))
            with self.assertRaisesRegex(ValueError,"rejection changed"):
                adapter.validate_receipt(receipt,payloads,b"config",b"query",before)

    def test_overflow_is_uncommitted_but_may_change_output(self):
        before,payloads,receipt = fixture(15)
        self.assertNotEqual(before,payloads[2])
        self.assertEqual(adapter.validate_receipt(receipt,payloads,b"config",b"query",before)[0],15)
        data=bytearray(payloads[2]);raw.put32(data,L.OUT_COMMIT,1);payloads[2]=bytes(data)
        receipt["buffers"][2].update(sha256=adapter.identity(payloads[2])["sha256"],
            artifact=dict(sha256=adapter.identity(payloads[2])["sha256"]))
        with self.assertRaisesRegex(ValueError,"committed"):
            adapter.validate_receipt(receipt,payloads,b"config",b"query",before)

    def test_image_role_types_and_termination_are_strict(self):
        before,payloads,original=fixture(0)
        edits=[
            lambda x:x["artifact"].update(sha256="0"*64),
            lambda x:x.update(termination_confirmed=1),
            lambda x:x.update(values=[False]),
            lambda x:x["buffers"][0].update(argument=False),
            lambda x:x["buffers"][0].update(kind="mutbuf"),
            lambda x:x["buffers"][0].update(byte_length=True),
            lambda x:x["buffers"][2]["artifact"].update(sha256="0"*64),
            lambda x:x.update(values=[0,0])]
        for edit in edits:
            with self.subTest(edit=edits.index(edit)):
                receipt=copy.deepcopy(original);edit(receipt)
                with self.assertRaises(ValueError):
                    adapter.validate_receipt(receipt,payloads,b"config",b"query",before)

    def test_readonly_content_is_bound(self):
        before,payloads,receipt=fixture(10)
        with self.assertRaisesRegex(ValueError,"readonly"):
            adapter.validate_receipt(receipt,payloads,b"changed",b"query",before)

    def test_atomic_save_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"record.json"
            adapter.save(path,dict(first=1))
            original=path.read_bytes()
            with self.assertRaises(FileExistsError):
                adapter.save(path,dict(second=2))
            self.assertEqual(path.read_bytes(),original)

    def test_partial_write_failure_has_no_final_name(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"record.json"
            real=adapter.os.fsync
            calls=[0]
            def fail_first(fd):
                calls[0]+=1
                if calls[0]==1:raise OSError("file-sync-original")
                return real(fd)
            with patch.object(adapter.os,"fsync",side_effect=fail_first):
                with self.assertRaisesRegex(OSError,"file-sync-original"):
                    adapter.save(path,dict(x=1))
            self.assertFalse(path.exists())

    def test_cleanup_preserves_primary_error(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"record.json"
            with patch.object(adapter.os,"link",side_effect=OSError("link-original")):
                with patch.object(adapter.os,"unlink",side_effect=OSError("cleanup-secondary")):
                    with self.assertRaisesRegex(OSError,"link-original") as caught:
                        adapter.save(path,dict(x=1))
            self.assertTrue(any("cleanup-secondary" in x for x in caught.exception.__notes__))

    def test_directory_sync_failure_is_not_reported_success(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"record.json"
            with patch.object(adapter,"syncdir",side_effect=OSError("directory-sync")):
                with self.assertRaisesRegex(OSError,"directory-sync"):
                    adapter.save(path,dict(x=1))
            self.assertTrue(path.exists())

    def test_returned_kernel_then_done_io_failure_fences_replay(self):
        with tempfile.TemporaryDirectory() as d:
            native,before,payloads,receipt=fake_native(d)
            real=adapter.save
            def fail_done(path,value):
                if Path(path).name=="DONE.json":raise OSError("completion-not-published")
                return real(path,value)
            with patch.object(adapter,"save",side_effect=fail_done):
                with self.assertRaisesRegex(OSError,"completion-not-published"):
                    native.invoke(b"config",b"query",before,"integer-bellman-native01/1")
            self.assertEqual(native.owner.calls,1)
            self.assertTrue((Path(d)/"calls/0001/RECEIPT.json").exists())
            self.assertFalse((Path(d)/"calls/0001/DONE.json").exists())
            self.assertTrue(native.fenced)
            with self.assertRaisesRegex(RuntimeError,"fenced"):
                native.invoke(b"config",b"query",before,"integer-bellman-native01/2")
            self.assertEqual(native.owner.calls,1)

    def test_existing_attempt_directory_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            native,before,*_=fake_native(d)
            (Path(d)/"calls/0001").mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                native.invoke(b"config",b"query",before,"integer-bellman-native01/1")
            self.assertEqual(native.owner.calls,0)
            self.assertTrue(native.fenced)

    def test_complete_response_can_be_reaudited_without_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            native,before,*_=fake_native(d)
            native.invoke(b"config",b"query",before,"integer-bellman-native01/1")
            directory=Path(d)/"calls/0001"
            self.assertEqual(qualifier.verify_call(directory,1,"d"*64),(10,before))
            self.assertEqual(native.owner.calls,1)
            done=json.loads((directory/"DONE.json").read_bytes());done["sequence"]=True
            (directory/"DONE.json").write_text(json.dumps(done))
            with self.assertRaisesRegex(ValueError,"identity"):
                qualifier.verify_call(directory,1,"d"*64)

    def test_overflow_fences_after_preserving_actual_buffers(self):
        with tempfile.TemporaryDirectory() as d:
            native,before,*_=fake_native(d,15)
            code,after,_=native.invoke(b"config",b"query",before,"integer-bellman-native01/1")
            self.assertEqual(code,15);self.assertNotEqual(after,before);self.assertTrue(native.fenced)
            self.assertTrue((Path(d)/"calls/0001/DONE.json").exists())

    def test_owned_budget_is_enforced_before_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            native,before,*_=fake_native(d);native.sequence=520
            with self.assertRaisesRegex(RuntimeError,"budget"):
                native.invoke(b"config",b"query",before,"integer-bellman-native01/521")
            self.assertEqual(native.owner.calls,0)

    def test_frozen_manifest_rejects_changed_source(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"source.py";path.write_bytes(b"original")
            frozen=qualifier.files_under(Path(d))
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"frozen member"):
                qualifier.verify_files(Path(d),frozen)

    def test_closed_receipt_requires_complete_release(self):
        valid=dict(closed=True,state="closed",active=[],blocked=[],released=["kernel"])
        adapter.validate_closed(valid)
        for update in (dict(closed=1),dict(closed=False),dict(state="active"),
            dict(active=["kernel"]),dict(blocked=["kernel"]),dict(active=()),dict(released=[])):
            changed={**valid,**update}
            with self.assertRaisesRegex(RuntimeError,"did not close"):
                adapter.validate_closed(changed)

    def test_close_saves_bad_raw_result_before_rejecting(self):
        class Owner:
            def close(self):
                return dict(closed=False,state="blocked",active=["kernel"],blocked=["kernel"],released=[])
        class Closed:
            def __init__(self):self.closed=False
            def close(self):self.closed=True
        with tempfile.TemporaryDirectory() as d:
            obj=adapter.NativeIntegerBellman.__new__(adapter.NativeIntegerBellman)
            obj.workdir=Path(d);obj.owner=Owner();service=Closed();journal=Closed()
            obj.service=service;obj.journal=journal
            with self.assertRaisesRegex(RuntimeError,"did not close"):
                obj.close()
            self.assertTrue((Path(d)/"OWNER_CLOSED.json").exists())
            self.assertTrue(service.closed and journal.closed)

    def test_exit_close_error_does_not_mask_primary(self):
        obj=adapter.NativeIntegerBellman.__new__(adapter.NativeIntegerBellman)
        original=OSError("original invocation error")
        with patch.object(obj,"close",side_effect=RuntimeError("blocked close")):
            obj.__exit__(OSError,original,None)
        self.assertTrue(any("blocked close" in x for x in original.__notes__))



if __name__=="__main__":
    unittest.main()

