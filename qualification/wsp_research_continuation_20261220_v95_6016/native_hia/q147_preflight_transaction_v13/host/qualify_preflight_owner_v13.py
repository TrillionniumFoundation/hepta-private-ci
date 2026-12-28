# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Twelve delta-only host fixtures. Pending the frozen root-approved request.

No hepta module, HIA parser/VM/native process, Actor, PMF, optimizer or new owner
authority is invoked. Explicit fixture objects model captured native receipts.
They cannot establish actual runtime origin or native success.
"""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import quality_contract_v11 as q
import preflight_contract_v12 as layout
import preflight_transaction_contract_v13 as policy
from owner_metadata_v2 import OwnerRejected, wire
from target012_binding_v1 import model, network_bytes
from rn32_target012_binding_v11 import PinnedRN32Endpoint
from fresh_producer_v11 import FixedFreshProducer
from fresh_preflight_cost_v13 import validate_policy
from fresh_preflight_owner_v13 import PreflightFreshQualityOwner
from native_q147_preflight_v13 import NativeQ147Preflight, decode_confirmed_certificate
from word_patch import TARGET, reference

INPUT_ROOT = OUTPUT = None
FIXTURE_COUNTS = {"native_OR_VM_process_starts":0, "Actor":0, "PMF":0,
                  "oracle_calls":0, "word_reference_calls":0, "explicit_fixture_invocations":0}
WORD_LEASE = {"id":"fixture-word-code-not-live","generation":"0",
              "artifact":{"id":"fixture-word-artifact","sha256":"a"*64}}
NORM_LEASE = {"id":"fixture-norm-code-not-live","generation":"0",
              "artifact":{"id":"fixture-norm-artifact","sha256":"b"*64}}


def fixture_origin(_self, label):
    return {"label":label, "fixture_only":True, "actual_runtime_origin_qualified":False}


class CapturedReferenceBackend:
    """Known fixture transport. The production constructor never accepts this type."""
    def __init__(self):
        self.artifacts, self.log, self.cap = {}, [], None
        self.style, self.before_invoke = "normal", None

    def put(self, raw, kind, metadata):
        ref={"id":"fixture-"+str(len(self.artifacts)),**q.pin(raw)}
        self.artifacts[ref["id"]]=(bytes(raw),deepcopy(ref))
        return ref

    def read(self, ref):
        raw,actual=self.artifacts[ref["id"]]
        assert wire(actual)==wire(ref)
        return raw

    @contextmanager
    def limited(self, cap):
        assert self.cap is None and type(cap) is int and cap>0
        self.cap=cap
        try:yield
        finally:self.cap=None

    def invoke(self, lease, function, arguments):
        assert self.cap is not None
        if self.before_invoke:self.before_invoke(lease,function)
        FIXTURE_COUNTS["explicit_fixture_invocations"]+=1
        image=bytes.fromhex(arguments[0]["bytes_hex"])
        if function==policy.ENTRY:
            assert wire(lease)==wire(NORM_LEASE)
            FIXTURE_COUNTS["oracle_calls"]+=1
            status,output=layout.reference_certificate(image)
            if self.style=="confirmed_radius_rejection":
                status=6
                output=layout._certificate(6,4324,4177,147,147,7,0,layout.THRESHOLD+1)
            # These are response fixtures, not injected failures of a live worker.
            confirmed=self.style!="unconfirmed"
            captured=image if self.style!="wrong_input" else image[:-1]+bytes([image[-1]^1])
            buffers=[("readbuf",captured),("mutbuf",output),("mutbuf",bytes(8192))]
        else:
            assert function==TARGET and wire(lease)==wire(WORD_LEASE)
            FIXTURE_COUNTS["word_reference_calls"]+=1
            status,output=reference(image,arguments[1]["byte_length"])
            confirmed=True
            buffers=[("readbuf",image),("mutbuf",output)]
        returned={"termination_confirmed":confirmed,"status":"returned" if confirmed else "unknown",
                  "values":[status],"artifact":deepcopy(lease["artifact"]),
                  "generation":lease["generation"],"buffers":[
                      {"argument":i,"kind":kind,"artifact":self.put(raw,"fixture-buffer",{})}
                      for i,(kind,raw) in enumerate(buffers)],
                  "fixture_only":True,"actual_native_execution":False,
                  "caller_quality_claim_ignored":True}
        if function==policy.ENTRY and self.style=="wrong_lease":
            returned["artifact"]={"id":"foreign-fixture","sha256":"c"*64}
        self.log.append({"native_calls":1 if confirmed else None,
                         "child_cpu_ns":0,"status":returned["status"],
                         "termination_confirmed":confirmed,"fixture_not_native_measurement":True,
                         "timeout_ms":self.cap,"function":function})
        return returned


class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs,cls.binders={},{}
        for name in q.ENDPOINTS:
            cls.inputs[name]={p.name:p.read_bytes() for p in (INPUT_ROOT/name).iterdir()}
            cls.binders[name]=PinnedRN32Endpoint(name,cls.inputs[name])

    def setUp(self):
        self.root=OUTPUT/self._testMethodName
        self.root.mkdir(mode=0o700)
        self.owner=None

    def tearDown(self):
        if self.owner is not None:self.owner.close()

    def make(self,endpoint="guard_rn32_v92"):
        binder=self.binders[endpoint]
        backend=CapturedReferenceBackend()
        producer=FixedFreshProducer.__new__(FixedFreshProducer)
        producer.cfg={"endpoint":endpoint}
        producer.configuration_sha256="5"*64
        producer.identity={"fixture_only":True,"configuration_sha256":"5"*64}
        scope=binder.scope("1"*64,"2"*64,"3"*64,"5"*64)
        gate=NativeQ147Preflight.__new__(NativeQ147Preflight)
        gate.backend,gate.binder,gate.scope=backend,binder,scope
        gate._lease=deepcopy(NORM_LEASE)
        gate._called=False
        gate._image=layout.pack_original_center_image(
            network_bytes(model(binder.parent)),network_bytes(model(binder.candidate)),binder.parent_q)
        gate._binding={"fixture_only":True,"actual_runtime_origin_qualified":False,
                       "lease":deepcopy(NORM_LEASE),"complete_image":q.pin(gate._image),
                       "original_center":q.pin(binder.parent_q)}
        self.backend,self.gate=backend,gate
        self.owner=PreflightFreshQualityOwner(self.root/"owner.sqlite3",backend,binder=binder,
            container_scope=scope,producer=producer,native_preflight=gate)
        head=self.owner.initialize(backend.put(binder.parent,"fixture-parent",{}))
        return binder,scope,head

    def trial(self,endpoint="guard_rn32_v92",qualified=True,style="normal"):
        binder,scope,head=self.make(endpoint)
        self.backend.style=style
        context={"fixture_only":True,"endpoint":endpoint}
        receipt={"termination_confirmed":True,"child_launched":False,"qualified":qualified,
                 "fixture_not_fresh_quality":True,"context_sha256":q.pin(wire(context))["sha256"]}
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin), \
             patch.object(FixedFreshProducer,"prepare",return_value=context), \
             patch.object(FixedFreshProducer,"run",return_value=receipt):
            result=self.owner.run_trial(head,WORD_LEASE)
        return binder,scope,head,result

    def test_01_explicit109second_threecall_contract_and_old_policy_rejection(self):
        p=validate_policy(policy.FIXED_COST)
        self.assertEqual((p["max_pages"],p["max_native_calls"],p["max_preflight_calls"]),(2,3,1))
        self.assertEqual(p["max_total_cpu_ms"],3*1000+p["quality_cpu_cap_ms"]+p["max_host_cpu_ms"])
        self.assertEqual((p["max_total_cpu_ms"],p["max_total_wall_ms"]),(109000,160000))
        with self.assertRaises(OwnerRejected):validate_policy(q.FIXED_COST)
        changed=dict(p);changed["max_native_calls"]=4
        with self.assertRaises(OwnerRejected):validate_policy(changed)

    def test_02_confirmed_complete_integer_certificate_and_exact_boundary(self):
        for total in (0,layout.THRESHOLD):
            raw=layout._certificate(0,4324,4177,147,147,total=total)
            gate=decode_confirmed_certificate(raw,0)
            self.assertTrue(gate["passed"])
            self.assertEqual(gate["square_integer_units"],str(total))
        raw=layout._certificate(6,4324,4177,147,147,7,0,layout.THRESHOLD+1)
        self.assertFalse(decode_confirmed_certificate(raw,6)["passed"])

    def test_03_known_early_rejection_profiles(self):
        for status in (1,2):
            self.assertFalse(decode_confirmed_certificate(b"\xa5"*640,status)["passed"])
        for status,raw in (
            (3,layout._certificate(3,0,0,0,0,1,0)),
            (3,layout._certificate(3,4324,4177,146,0,3,146)),
            (4,layout._certificate(4,4272,4128,0,0,2,4272))):
            self.assertFalse(decode_confirmed_certificate(raw,status)["passed"])

    def test_04_malformed_conflicting_or_internal_result_not_known_pass(self):
        valid=layout._certificate(0,4324,4177,147,147,total=0)
        bads=[(valid[:-1],0),(valid,True),(valid,5),
              (layout._certificate(0,4324,4177,147,147,total=layout.THRESHOLD+1),0),
              (layout._certificate(0,4323,4177,147,147,total=0),0),
              (layout._certificate(7,4324,4177,147,147,4,0),7)]
        for raw,status in bads:
            with self.assertRaises(RuntimeError):decode_confirmed_certificate(raw,status)

    def test_05_actual_shaped_capture_is_decoded_and_input_bound(self):
        self.make()
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin),self.backend.limited(1000):
            result=self.gate.invoke_once()
        self.assertTrue(result["gate"]["passed"])
        self.assertEqual(result["complete_image"],q.pin(self.gate._image))
        self.assertEqual(result["complete_certificate"]["bytes"],640)
        self.assertTrue(result["native_raw_certificate_words_recovered"])
        self.assertFalse(result["fresh_quality_evaluated"])

    def test_06_wrong_capture_or_lease_is_unknown_and_not_replayed(self):
        self.make()
        self.backend.style="wrong_input"
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin),self.backend.limited(1000):
            with self.assertRaises(RuntimeError):self.gate.invoke_once()
            with self.assertRaises(OwnerRejected):self.gate.invoke_once()
        self.assertEqual(len(self.backend.log),1)
        # Separate fixture objects; the first retained gate remains called.
        other=NativeQ147Preflight.__new__(NativeQ147Preflight)
        other.__dict__=self.gate.__dict__.copy()
        other._called=False
        other.backend=CapturedReferenceBackend()
        other.backend.style="wrong_lease"
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin),other.backend.limited(1000):
            with self.assertRaises(RuntimeError):other.invoke_once()
        self.assertEqual(len(other.backend.log),1)
        self.assertEqual(len(self.backend.log),1)
        self.assertTrue(self.gate._called)

    def test_07_complete_cost_is_retained_before_each_fixture_effect(self):
        binder,scope,head=self.make()
        snapshots=[]
        self.backend.before_invoke=lambda _l,_f:snapshots.append(self.owner.budget_status(scope["stage_request_key"]))
        context={"fixture_only":True}
        receipt={"termination_confirmed":True,"qualified":True,"child_launched":False,
                 "context_sha256":q.pin(wire(context))["sha256"]}
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin), \
             patch.object(FixedFreshProducer,"prepare",return_value=context), \
             patch.object(FixedFreshProducer,"run",return_value=receipt):
            result=self.owner.run_trial(head,WORD_LEASE)
        self.assertEqual(len(snapshots),3)
        for s in snapshots:
            self.assertEqual(s["planned_native_cpu_cap_ns"],3000000000)
            self.assertEqual(s["planned_quality_cpu_cap_ns"],91000000000)
            self.assertEqual(s["preflight_calls_charged"],1)
        self.assertEqual([s["native_calls_charged"] for s in snapshots],[1,2,3])
        self.assertEqual([s["pages_charged"] for s in snapshots],[0,1,2])
        cost=self.owner.budget_status(scope["stage_request_key"])
        self.assertEqual(cost["status"],"complete")
        self.assertEqual(cost["native_cpu_charged_ns"],3000000000)
        self.assertTrue(cost["preflight_passed"])
        self.assertEqual([x["phase"] for x in cost["calls"]],["preflight","forward","inverse"])
        self.assertEqual(self.owner.read(result["inverse"]["inverse_artifact"]),binder.parent)

    def test_08_confirmed_norm_rejection_keeps_parent_and_prevents_quality(self):
        binder,scope,head=self.make()
        self.backend.style="confirmed_radius_rejection"
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin), \
             patch.object(FixedFreshProducer,"prepare") as prepare, \
             patch.object(FixedFreshProducer,"run") as run:
            result=self.owner.run_trial(head,WORD_LEASE)
        self.assertEqual(result["stage"]["code"],"E_V13_NATIVE_PREFLIGHT_REJECTED")
        self.assertIsNone(result["quality"]);self.assertIsNone(result["inverse"])
        prepare.assert_not_called();run.assert_not_called()
        cost=self.owner.budget_status(scope["stage_request_key"])
        self.assertEqual((cost["status"],cost["native_calls_charged"],cost["pages_charged"]),("complete",1,0))
        self.assertFalse(cost["preflight_passed"])
        self.assertEqual(self.owner.inspect()["state"],"ready")
        self.assertEqual(self.owner.read(self.owner.inspect()["artifact"]),binder.parent)

    def test_09_unknown_preflight_preserves_original_charge_and_refuses_replay(self):
        binder,scope,head=self.make()
        self.backend.style="unconfirmed"
        with patch.object(NativeQ147Preflight,"_check_origin",fixture_origin):
            with self.assertRaises(RuntimeError):self.owner.run_trial(head,WORD_LEASE)
            before=self.owner.budget_status(scope["stage_request_key"])
            with self.assertRaises(OwnerRejected):self.owner.run_trial(head,WORD_LEASE)
        self.assertEqual(before,self.owner.budget_status(scope["stage_request_key"]))
        self.assertEqual((before["status"],before["native_calls_charged"],before["pages_charged"]),("unknown",1,0))
        self.assertEqual(before["calls"][0]["outcome"],"intent")
        self.assertEqual(len(self.backend.log),1)

    def test_10_failed_quality_fixture_still_uses_same_owner_full_inverse(self):
        binder,scope,head,result=self.trial("naive_rn32_v91",False)
        self.assertEqual(result["inverse"]["reason"],"QUALITY_FAILED_AUTOMATIC_INVERSE")
        cost=self.owner.budget_status(scope["stage_request_key"])
        self.assertEqual((cost["native_calls_charged"],cost["pages_charged"],len(cost["quality_calls"])),(3,2,1))
        self.assertTrue(cost["preflight_passed"])
        self.assertFalse(result["inverse"]["quality_qualified"])
        self.assertEqual(self.owner.read(result["inverse"]["inverse_artifact"]),binder.parent)

    def test_11_parameter_page_cannot_skip_original_preflight(self):
        binder,scope,head=self.make()
        import time
        self.owner._entry_cpu_ns=time.process_time_ns()
        request={"fixture_only":"direct-page-must-reject"}
        with self.assertRaises(OwnerRejected) as caught:
            self.owner._phase_run(scope["stage_request_key"],head,request,"forward",
                lambda:self.owner._page("buffer",WORD_LEASE,binder.parent_q,binder.edits()),
                plan=self.owner._plan(head,binder.edits(),"buffer"),lease=WORD_LEASE)
        self.assertEqual(caught.exception.code,"E_V13_PREFLIGHT_REQUIRED")
        self.assertEqual(len(self.backend.log),0)

    def test_12_complete_lifecycle_replay_does_not_reset_preflight_or_cost(self):
        binder,scope,head,result=self.trial()
        before=self.owner.budget_status(scope["stage_request_key"])
        with self.assertRaises(OwnerRejected):self.owner.run_trial(head,WORD_LEASE)
        self.assertEqual(before,self.owner.budget_status(scope["stage_request_key"]))
        self.assertEqual(len(self.backend.log),3)
        self.assertEqual(result["inverse"]["reason"],"QUALITY_PASSED_ISOLATED_TRIAL_RESTORED")

