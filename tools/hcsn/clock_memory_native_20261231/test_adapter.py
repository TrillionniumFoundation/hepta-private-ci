"""Finite mechanical adapter checks; every execution is an explicit test double."""
import copy
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest import mock
from . import adapter as A
from . import qualify_native as Q


def receipt(payloads, status=0):
    artifact=dict(id="mechanical-image",uri="mechanical://image",sha256=A.IMAGE["sha256"])
    result=dict(artifact=artifact,generation="1",status="returned",termination_confirmed=True,values=[status],buffers=[])
    for index,(data,kind) in enumerate(zip(payloads,("readbuf","readbuf","mutbuf"))):
        sha=A.identity(data)["sha256"]
        result["buffers"].append(dict(argument=index,kind=kind,byte_length=len(data),sha256=sha,
            artifact=dict(id="mechanical-buffer-"+str(index),uri="mechanical://buffer/"+str(index),sha256=sha)))
    return result


def fake_native(workdir,config=b"cfg",query=b"input",before=b"old",after=b"new",status=0):
    payloads=[config,query,after]
    saved=receipt(payloads,status)
    objects={item["artifact"]["id"]:data for item,data in zip(saved["buffers"],payloads)}
    class FakeStore:
        def get(self,ref):return objects[ref["id"]],{}
    class FakeOwner:
        calls=0
        def invoke(self,*args):
            self.calls+=1
            return copy.deepcopy(saved)
    native=A.NativeClockMemory.__new__(A.NativeClockMemory)
    native.workdir=Path(workdir);native.workdir.mkdir()
    native.sequence=0;native.fenced=False;native.protocol_sha256="a"*64
    native.owner=FakeOwner();native.service=types.SimpleNamespace(store=FakeStore(),close=lambda:None)
    native.journal=None
    native.owner.close=lambda:dict(closed=True,state='closed',active=[],blocked=[],released=['kernel'])
    native.acquired=dict(artifact=saved["artifact"],generation="1")
    return native,(config,query,before),saved


class Mechanical(unittest.TestCase):
    def test_valid_three_buffers_and_both_rejects(self):
        for code in (0,10,13):
            before=b"old";after=b"new" if code==0 else before
            p=[b"c",b"x",after]
            self.assertEqual(A.validate_receipt(receipt(p,code),p,b"c",b"x",before),(code,after))

    def test_status_boolean_and_unknown_rejected(self):
        p=[b"c",b"x",b"s"]
        for code in (False,True,11,15,-1):
            with self.assertRaises(ValueError):A.validate_receipt(receipt(p,code),p,b"c",b"x",b"s")

    def test_buffer_boolean_indices_and_extents_rejected(self):
        p=[b"c",b"x",b"s"]
        for field in ("argument","byte_length"):
            r=receipt(p);r["buffers"][0][field]=False if field=="argument" else True
            with self.assertRaises(ValueError):A.validate_receipt(r,p,b"c",b"x",b"s")

    def test_role_image_and_readonly_binding(self):
        p=[b"c",b"x",b"s"]
        changes=[lambda r:r["artifact"].update(sha256="0"*64),
                 lambda r:r["buffers"][2].update(kind="readbuf"),
                 lambda r:r.update(termination_confirmed=1)]
        for change in changes:
            r=receipt(p);change(r)
            with self.assertRaises(ValueError):A.validate_receipt(r,p,b"c",b"x",b"s")
        with self.assertRaises(ValueError):A.validate_receipt(receipt(p),p,b"wrong",b"x",b"s")

    def test_normal_rejection_requires_entire_buffer(self):
        p=[b"c",b"x",b"changed"]
        for code in (10,13):
            with self.assertRaises(ValueError):A.validate_receipt(receipt(p,code),p,b"c",b"x",b"unchang")

    def test_actual_lease_identity_and_generation(self):
        r=receipt([b"c",b"x",b"s"]);acquired=dict(artifact=copy.deepcopy(r["artifact"]),generation="1")
        A.validate_lease_receipt(r,acquired)
        for changed in (dict(artifact=dict(r["artifact"],id="another"),generation="1"),
                        dict(artifact=r["artifact"],generation=1),
                        dict(artifact=r["artifact"],generation="2")):
            with self.assertRaises(ValueError):A.validate_lease_receipt(changed,acquired)

    def test_strict_closed_receipt(self):
        good=dict(closed=True,state="closed",active=[],blocked=[],released=["kernel"])
        A.validate_closed(good)
        for patch in (dict(closed=1),dict(state="closing"),dict(active=["kernel"]),dict(blocked=["kernel"]),dict(released=[])):
            with self.assertRaises(RuntimeError):A.validate_closed(dict(good,**patch))

    def test_durable_call_binding_and_retained_readback(self):
        with tempfile.TemporaryDirectory() as folder:
            native,values,_=fake_native(Path(folder)/"run")
            code,after,_=native.invoke(*values,"clock-memory-native01/1")
            self.assertEqual((code,after),(0,b"new"))
            self.assertEqual(native.owner.calls,1)
            directory=native.workdir/"calls/0001"
            self.assertEqual(Q.verify_call(directory,1,"a"*64,native.acquired),(0,b"new"))
            done=Q.read(directory/"DONE.json");done["sequence"]=True
            (directory/"DONE.json").write_bytes(A.canonical(done))
            with self.assertRaises(ValueError):Q.verify_call(directory,1,"a"*64,native.acquired)

    def test_receipt_io_failure_after_pure_call_fences_without_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            native,values,_=fake_native(Path(folder)/"run")
            original=A.save
            def selected(path,value):
                if Path(path).name=="RECEIPT.json":raise OSError("synthetic receipt persistence failure")
                return original(path,value)
            with mock.patch.object(A,"save",side_effect=selected):
                with self.assertRaisesRegex(OSError,"synthetic receipt"):
                    native.invoke(*values,"clock-memory-native01/1")
            self.assertTrue(native.fenced);self.assertEqual(native.owner.calls,1)
            self.assertTrue((native.workdir/"calls/0001/INTENT.json").exists())
            self.assertFalse((native.workdir/"calls/0001/DONE.json").exists())
            with self.assertRaises(RuntimeError):native.invoke(*values,"clock-memory-native01/2")
            self.assertEqual(native.owner.calls,1)

    def test_request_order_and_budget_prevent_execution(self):
        with tempfile.TemporaryDirectory() as folder:
            native,values,_=fake_native(Path(folder)/"run")
            with self.assertRaises(ValueError):native.invoke(*values,"clock-memory-native01/2")
            self.assertEqual(native.owner.calls,0)
            native.sequence=153
            with self.assertRaises(RuntimeError):native.invoke(*values,"clock-memory-native01/154")
            self.assertEqual(native.owner.calls,0)

    def test_closed_adapter_rejects_before_intent_or_sequence(self):
        with tempfile.TemporaryDirectory() as folder:
            native,values,_=fake_native(Path(folder)/"run")
            owner=native.owner
            native.close()
            self.assertTrue(native.fenced)
            with self.assertRaises(RuntimeError):native.invoke(*values,"clock-memory-native01/1")
            self.assertEqual(native.sequence,0);self.assertEqual(owner.calls,0)
            self.assertFalse((native.workdir/"calls").exists())

    def test_primary_persistence_error_survives_cleanup_error(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"result"
            with mock.patch.object(A.os,"fsync",side_effect=OSError("primary sync failure")),mock.patch.object(A.os,"unlink",side_effect=OSError("secondary unlink failure")):
                with self.assertRaisesRegex(OSError,"primary sync failure") as seen:A.write_bytes(target,b"x")
            self.assertFalse(target.exists())
            self.assertTrue(any("secondary unlink" in note for note in seen.exception.__notes__))

    def test_atomic_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"result";A.write_bytes(target,b"first")
            with self.assertRaises(FileExistsError):A.write_bytes(target,b"second")
            self.assertEqual(target.read_bytes(),b"first")

    def test_admission_count_types_and_image(self):
        with tempfile.TemporaryDirectory() as folder:
            def row():
                return dict(started=True,termination_confirmed=True,returncode=0,wall_ns="1",
                    report=dict(complete=True,artifact_sha256=A.IMAGE["sha256"],completed_cases=3,planned_cases=3,
                        warmup=0,repetitions=1,measured_calls=3,total_native_ns="1"))
            obj=dict(native_runs={role:dict(normal=row()) for role in ("baseline","candidate")})
            path=Path(folder)/"measurements.json";path.write_bytes(A.canonical(obj))
            self.assertEqual(A.admission_summary(folder)["measured_calls"],6)
            obj["native_runs"]["candidate"]["normal"]["report"]["repetitions"]=True
            path.write_bytes(A.canonical(obj))
            with self.assertRaises(RuntimeError):A.admission_summary(folder)


if __name__=="__main__":
    unittest.main()
