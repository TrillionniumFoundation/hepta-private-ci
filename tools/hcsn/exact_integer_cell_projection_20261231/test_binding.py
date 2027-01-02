"""Mechanical composition invariants using explicitly non-native fixtures."""
from dataclasses import replace
from fractions import Fraction as F
import io
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

import numpy as np

from . import binding
from ..exact_integer_belief_20261231.test_integer import fixture


class ReferenceProjection:
    """Test double; these invocations are never counted as HIA calls."""
    def __init__(self):
        self.receipt = dict(source=dict(binding.PROJECTION_SOURCE), native_image=dict(binding.PROJECTION_IMAGE),
                            installation={"fixture":"mechanical reference only; no actual native execution"})
        self.calls, self.fixed = [], None

    def project(self, payload):
        self.calls.append(payload)
        if self.fixed is not None:
            expected_input, output = self.fixed
            assert payload == expected_input
            return 0, output, {"kind":"mechanical fixed output"}
        k, limbs, cursor, _ = binding.projection_raw.parse_input(payload)
        code, after = binding.projection_raw.reference(payload, binding.projection_raw.pack_output(k, limbs, cursor))
        return code, after, {"kind":"mechanical direct-division reference"}


class ReferenceAlpha:
    def __init__(self):
        self.receipt = dict(source=dict(binding.ALPHA_SOURCE), native_image=dict(binding.ALPHA_IMAGE),
                            installation={"fixture":"mechanical reference only; no actual native execution"})
        self.calls, self.damage = [], False

    def query(self, config, state):
        self.calls.append((config, state))
        code, after = binding.legacy.alpha_raw.reference(config, state)
        if self.damage:
            after = after[:12]+struct.pack("<I", 999)+after[16:]
        return code, after, {"kind":"mechanical direct alpha reference"}


class BindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weights = fixture().dumps()
        model = fixture()
        cls.head_weights, _ = binding.legacy.compiler.compile_head(model, np.eye(2,dtype="<f4"),
            np.zeros(2,dtype="<f4"),np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"),2)

    def setUp(self):
        self.projection, self.alpha = ReferenceProjection(), ReferenceAlpha()
        self.bank = binding.BoundExactBank(self.weights, binding.QUALIFIED_BANK_RUNTIME, 50, 49)
        self.runtime = binding.runtime_identity(self.projection, self.alpha, self.bank)[0]
        self.head = binding.BoundProjectedNDUHead(self.head_weights, self.bank, self.runtime)

    def state(self, masses, cursor):
        return replace(self.bank.initial(), payload=binding.legacy.codec.encode_payload(masses,1,50,cursor))

    def test_default_route_consumes_supplied_projection_without_host_floor(self):
        state = self.bank.initial()
        _, projected = binding.projection_raw.reference(state.payload,binding.projection_raw.pack_output(1,50))
        self.projection.fixed = (state.payload, projected)
        before = self.bank.checkpoint(state)
        with patch.object(binding.legacy,"project",side_effect=AssertionError("host floor forbidden")), \
                patch.object(binding.projection_raw,"reference",side_effect=AssertionError("oracle forbidden")):
            decision, receipts = self.head.query(self.projection,self.alpha,state)
        self.assertEqual(decision["kind"],"observe")
        self.assertFalse(decision["host_projection_quotient_used"])
        self.assertEqual(set(receipts),{"projection","alpha"})
        self.assertEqual(self.bank.checkpoint(state),before)
        self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),(1,1))

    def test_all_state_and_combined_runtime_identities_reject_preinvoke(self):
        for field in ("model_id","weights_id","config_id","budget_id","runtime_id"):
            with self.assertRaises(ValueError):
                self.head.query(self.projection,self.alpha,replace(self.bank.initial(),**{field:"0"*64}))
        wrong = replace(self.head,runtime_id="0"*64)
        with self.assertRaises(ValueError):wrong.query(self.projection,self.alpha,self.bank.initial())
        self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),(0,0))

    def test_zero_invalid_extent_and_wrong_state_type_reject_preinvoke(self):
        for payload in (binding.legacy.codec.encode_payload([1,0],1,50,1), b"bad", self.bank.genesis+b"x"):
            with self.assertRaises(ValueError):
                self.head.query(self.projection,self.alpha,replace(self.bank.initial(),payload=payload))
        cpu = binding.legacy.admission.ExactBank(self.weights,50,49)
        with self.assertRaises(ValueError):self.head.query(self.projection,self.alpha,cpu.initial())
        self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),(0,0))

    def test_complete_head_readmission_and_cost_edit_reversion(self):
        costly,_ = binding.legacy.compiler.compile_head(self.bank.model,np.eye(2,dtype="<f4"),
            np.zeros(2,dtype="<f4"),np.ones(1,dtype="<f4"),np.ones(1,dtype="<f4"),2)
        edited = binding.BoundProjectedNDUHead(costly,self.bank,self.runtime)
        restored = binding.BoundProjectedNDUHead(self.head_weights,self.bank,self.runtime)
        state = self.bank.initial()
        before = self.bank.checkpoint(state)
        decisions=[h.query(self.projection,self.alpha,state,2)[0] for h in (self.head,edited,restored)]
        self.assertEqual([d["kind"] for d in decisions],["observe","terminal","observe"])
        self.assertNotEqual(edited.head_id,self.head.head_id)
        self.assertEqual(restored.head_id,self.head.head_id)
        self.assertEqual(self.bank.checkpoint(state),before)

    def test_stored_coefficient_edit_without_semantic_recompilation_rejected(self):
        meta,arrays=binding.legacy.alpha_model.unpack(self.head_weights)
        arrays["genesis_0"][0,0]=np.float32(0.25)
        out=io.BytesIO()
        np.savez(out,metadata=np.frombuffer(binding.canonical(meta),dtype="u1"),**arrays)
        with self.assertRaises(ValueError):binding.BoundProjectedNDUHead(out.getvalue(),self.bank,self.runtime)
        self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),(0,0))

    def test_every_project_dependency_change_rejects_preinvoke(self):
        original=Path.read_bytes
        paths=[Path(binding.__file__)]+[Path(m.__file__) for m in binding.dependencies()]
        paths += [Path(binding.projection_raw.__file__).with_name("exact_project_q30.hepta"),
                  Path(binding.legacy.integer_raw.__file__).with_name("exact_bank_step.hepta"),
                  Path(binding.legacy.alpha_raw.__file__).with_name("ndu_alpha_q30.hepta")]
        for target in paths:
            def changed(path, target=target):
                data=original(path)
                return data+b"\nchanged dependency" if path==target else data
            with patch.object(Path,"read_bytes",changed):
                with self.assertRaises(ValueError):self.head.query(self.projection,self.alpha,self.bank.initial())
        self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),(0,0))

    def test_both_native_sources_images_and_installations_are_bound(self):
        for native in (self.projection,self.alpha):
            for field in ("source","native_image","installation"):
                before=native.receipt[field]
                try:
                    native.receipt[field]={"bytes":1,"sha256":"0"*64} if field!="installation" else {"changed":True}
                    with self.assertRaises(ValueError):self.head.query(self.projection,self.alpha,self.bank.initial())
                finally:native.receipt[field]=before
        self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),(0,0))

    def test_incorrect_native_projection_is_rejected_before_alpha(self):
        state=self.state([1,2],1)
        _,good=binding.projection_raw.reference(state.payload,binding.projection_raw.pack_output(1,50,1))
        bad_words=bytearray(good)
        a,b=struct.unpack_from("<II",good,16)
        struct.pack_into("<II",bad_words,16,a+1,b-1)
        bad_scratch=bytearray(good);bad_scratch[-1]=1
        for after in (bytes(bad_words),bytes(bad_scratch),good[:12]+struct.pack("<I",2)+good[16:]):
            self.projection.fixed=(state.payload,after)
            with self.assertRaises((ValueError,RuntimeError)):self.head.query(self.projection,self.alpha,state,0)
        self.assertEqual(len(self.alpha.calls),0)

    def test_alpha_cannot_modify_query_view_or_recurrent_state(self):
        state=self.state([1,2**1000],19)
        before=self.bank.checkpoint(state)
        self.alpha.damage=True
        with self.assertRaises(RuntimeError):self.head.query(self.projection,self.alpha,state,0)
        self.assertEqual(self.bank.checkpoint(state),before)

    def test_step_and_limb_budgets_limit_planning_before_native(self):
        for limbs,max_steps,cursor,masses in ((50,1,1,[3,1]),(2,4,2,[1<<40,1<<40])):
            bank=binding.BoundExactBank(self.weights,binding.QUALIFIED_BANK_RUNTIME,limbs,max_steps)
            state=replace(bank.initial(),payload=binding.legacy.codec.encode_payload(masses,1,limbs,cursor))
            head=binding.BoundProjectedNDUHead(self.head_weights,bank,self.runtime)
            decision,_=head.query(self.projection,self.alpha,state)
            self.assertEqual((decision["feasible_horizon"],decision["remaining_horizon"],decision["kind"]),(0,0,"terminal"))
            before=(len(self.projection.calls),len(self.alpha.calls))
            with self.assertRaises(ValueError):head.query(self.projection,self.alpha,state,1)
            self.assertEqual((len(self.projection.calls),len(self.alpha.calls)),before)

    def test_long_fraction_output_and_exact_value_intervals(self):
        limit=sys.get_int_max_str_digits()
        bank=binding.BoundExactBank(self.weights,binding.QUALIFIED_BANK_RUNTIME,1023,1023)
        masses=[65535**1023,1]
        state=replace(bank.initial(),payload=binding.legacy.codec.encode_payload(masses,1,1023,1023))
        head=binding.BoundProjectedNDUHead(self.head_weights,bank,self.runtime)
        before=bank.checkpoint(state)
        decision,_=head.query(self.projection,self.alpha,state,0)
        self.assertGreater(len(decision["projection_l1_error_fraction"]),4300)
        low,high=map(binding.parse_fraction_text,decision["optimal_value_interval_at_exact_belief"])
        self.assertLessEqual(low,F(masses[0],sum(masses)))
        self.assertGreaterEqual(high,F(masses[0],sum(masses)))
        self.assertEqual(bank.checkpoint(state),before)
        self.assertEqual(sys.get_int_max_str_digits(),limit)


if __name__=="__main__":
    unittest.main()
