"""Reject semantic substitutions before any native invocation."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from ..numeric_belief_20261231.compiler import compile_bank
from ..numeric_bank_native_20261231.binding import BoundNumericBank
from ..numeric_bank_native_20261231 import binding as bank_binding
from ..ndu_alpha_20261231.compiler import compile_head
from .binding import BoundNDUHead, runtime_identity
from .raw import config, BIAS


class NeverInvoke:
    receipt=dict(source=dict(sha256="synthetic-admission-only"),native_image=dict(sha256="no-execution"),installation={})
    def query(self,*args):raise AssertionError("invalid admission reached invocation")


class BindingTests(unittest.TestCase):
    def test_transport_loader_and_filter_source_changes_invalidate_runtime(self):
        identity,record=runtime_identity(self.native)
        for module in (bank_binding.floating,bank_binding.hia_loader,
                bank_binding.native_f32_patch_adapter,bank_binding.native_regime):
            self.assertIn(module.__name__,record["dependencies"])
            with self.subTest(module=module.__name__),tempfile.TemporaryDirectory() as directory:
                altered=Path(directory)/"changed.py"
                altered.write_bytes(Path(module.__file__).read_bytes()+b"\n# source identity change\n")
                with patch.object(module,"__file__",str(altered)):
                    self.assertNotEqual(identity,runtime_identity(self.native)[0])
                    with self.assertRaisesRegex(ValueError,"runtime"):
                        self.bound.query(self.native,self.bank.initial(),2)
            self.assertEqual(identity,runtime_identity(self.native)[0])

    def test_raw_serializer_rejects_fractional_ragged_and_boolean_coefficients(self):
        for rows in ([[.5,0],[0,1]],[[1,2],[3],[4,5,6]],[[True,0],[0,1]],[[BIAS+1,0],[0,1]]):
            with self.assertRaises(ValueError):config(rows,0)
        for phase in (True,-1,2):
            with self.assertRaises(ValueError):config([[1,0],[0,1]],phase)

    def setUp(self):
        self.model,_=compile_bank((.75,),(.125,))
        self.bank=BoundNumericBank(self.model.dumps(),"1"*64)
        self.profile=(np.eye(2,dtype="<f4"),np.zeros(2,dtype="<f4"),np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"))
        self.weights,_=compile_head(self.model,*self.profile,horizon=2)
        self.native=NeverInvoke()
        self.bound=BoundNDUHead(self.weights,self.bank,runtime_identity(self.native)[0])

    def test_exact_words_and_immutable_archive_binding(self):
        self.assertEqual(self.bound.head_id,self.bound.head.identity)
        self.assertEqual(len(self.bound.configs),6)
        self.assertEqual(len(self.bound.configs["ordinary_2"]),16+4*2*38)
        with self.assertRaises(TypeError):self.bound.configs["ordinary_2"]=b"substitution"
        with self.assertRaises(AttributeError):self.bound.weights=b"substitution"
        with self.assertRaises(ValueError):self.bound.head.weights["ordinary_2"][0,0]=.5

    def test_old_state_schema_model_archive_runtime_rejected(self):
        original=self.bank.initial()
        for bad in (self.model.initial(),replace(original,model_id="0"*64),replace(original,weights_id="0"*64),
                    replace(original,runtime_id="0"*64),replace(original,config_id="0"*64)):
            with self.subTest(state=type(bad).__name__),self.assertRaises(ValueError):self.bound.query(self.native,bad)
        stale=BoundNDUHead(self.weights,self.bank,"2"*64)
        with self.assertRaisesRegex(ValueError,"runtime"):stale.query(self.native,original)

    def test_every_weight_must_be_exact_q24(self):
        profile=list(self.profile);profile[0]=np.array([[2**-25,0.],[0.,1.]],dtype="<f4")
        weights,_=compile_head(self.model,*profile,horizon=0)
        with self.assertRaisesRegex(ValueError,"exact Q24"):BoundNDUHead(weights,self.bank,"2"*64)

    def test_native_budget_is_explicit_and_horizon_is_bounded(self):
        profile=(np.zeros((7,2),dtype="<f4"),np.zeros(7,dtype="<f4"),np.zeros(1,dtype="<f4"),np.ones(1,dtype="<f4"))
        weights,_=compile_head(self.model,*profile,horizon=2)
        with self.assertRaisesRegex(ValueError,"row budget"):BoundNDUHead(weights,self.bank,"2"*64)
        for horizon in (-1,3,True):
            with self.assertRaisesRegex(ValueError,"horizon"):self.bound.query(self.native,self.bank.initial(),horizon)


if __name__=="__main__":unittest.main()
