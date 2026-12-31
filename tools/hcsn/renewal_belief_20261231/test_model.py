"""Mechanical semantics only: no task family, benchmark seed or candidate selection."""
from dataclasses import replace
from pathlib import Path
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from fractions import Fraction

import numpy as np

from .compiler import compile_profile
from .model import RenewalBelief,RenewalState,RUNTIME_ID,ARRAYS,BASE_NPZ_SHA,sha,read_arrays,MAX_STATE_BYTES
from .reference import MatrixOracle

ROOT=Path(__file__).resolve().parents[3]
BASE=ROOT/"evidence/renewal-development/base.npz"


class RenewalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=BASE.read_bytes();cls.model,cls.spec=compile_profile(cls.raw)

    def test_complete_exact_stored_weights_and_identity(self):
        m=self.model
        self.assertEqual(sha(m.base_raw),BASE_NPZ_SHA)
        self.assertEqual(m.base_raw,self.raw)
        self.assertEqual(self.spec["complete_f32_word_count"],17322)
        self.assertEqual(m.dumps(),compile_profile(self.raw)[0].dumps())
        for name in ARRAYS:
            value=getattr(m,name)
            self.assertEqual(value.dtype,np.dtype("<f4"))
            self.assertFalse(value.flags.writeable)
        np.testing.assert_array_equal(m.transition.astype(np.float64).sum(axis=0),np.ones(128))
        self.assertEqual(RenewalBelief.loads(m.dumps()).dumps(),m.dumps())

    def test_full_matrix_fraction_short_strings(self):
        m=self.model
        for text in ("+","-","+-","-+","+--+","++-","--+"):
            state=m.initial();oracle=MatrixOracle(m.dumps())
            for sign in text:
                before=m.forecast_plus(state)
                self.assertAlmostEqual(before,float(oracle.forecast_plus()),places=13)
                observation=1 if sign=="+" else -1
                state,evidence=m.step(observation,state)
                expected=oracle.step(observation)
                self.assertAlmostEqual(evidence,float(expected),places=13)
                np.testing.assert_allclose(state.joint,np.array([float(x) for x in oracle.joint]),rtol=0,atol=2e-14)
                np.testing.assert_allclose(m.outputs(state),np.array([float(x) for x in oracle.outputs()]),rtol=0,atol=2e-14)
                self.assertAlmostEqual(float(state.joint.sum()),1.,places=13)

    def test_preserved_base_port_bitwise_and_pure_queries(self):
        m=self.model;state=m.initial();base=m.base.initial()
        for sign in "+-++--+++---"*4:
            self.assertEqual(m.base_forecast_plus(state),m.base.forecast_plus(base))
            old=m.checkpoint(state)
            m.outputs(state);m.forecast_plus(state);m.base_outputs(state)
            self.assertEqual(m.checkpoint(state),old)
            observation=1 if sign=="+" else -1
            state,_=m.step(observation,state);base,_=m.base.step(observation,base)
            self.assertEqual(m.base.checkpoint(state.base),m.base.checkpoint(base))
            np.testing.assert_array_equal(m.base_outputs(state),m.base.outputs(base))

    def test_first_observation_does_not_renew(self):
        m=self.model;state,_=m.step(1,m.initial())
        expected=m.reset.astype(np.float64)*m.emission[1].astype(np.float64)
        expected/=expected.sum()
        np.testing.assert_allclose(np.exp(state.log_renewal),expected,rtol=0,atol=2e-16)
        premature=m.transition.astype(np.float64)@m.reset.astype(np.float64)
        premature*=m.emission[1].astype(np.float64);premature/=premature.sum()
        self.assertGreater(float(abs(premature-expected).max()),1e-4)

    def test_identity_clock_norm_and_input_rejections(self):
        m=self.model;state,_=m.step(1,m.initial())
        cases=(replace(state,model_id="wrong"),replace(state,runtime_id="wrong"),
               replace(state,cursor=2),replace(state,cursor=True),
               replace(state,log_gate=state.log_gate+1),
               replace(state,log_gate=state.log_gate.astype("<f4")),
               replace(state,log_renewal=state.log_renewal[:-1]))
        for value in cases:
            with self.assertRaises(ValueError):m.validate(value)
        for value in (0,2,True,1.,np.int64(1)):
            with self.assertRaises(ValueError):m.step(value,state)
        with self.assertRaises(ValueError):state.log_renewal[0]=0
        with self.assertRaises(AttributeError):m.parent="changed"

    def test_archive_schema_payload_and_topology_rejections(self):
        m=self.model
        with np.load(io.BytesIO(m.dumps()),allow_pickle=False) as a:
            original={k:a[k].copy() for k in a.files}
        variants=[]
        value=dict(original);meta=json.loads(value["metadata"].tobytes());meta["schema"]="old"
        value["metadata"]=np.frombuffer(json.dumps(meta).encode(),dtype="u1");variants.append(value)
        value=dict(original);value["reset"]=value["reset"].astype("<f8");variants.append(value)
        value=dict(original);value["transition"]=value["transition"].copy();value["transition"][0,1]+=np.float32(1/1024);variants.append(value)
        value=dict(original);value["branch_prior"]=np.array([.25,.75],dtype="<f4");variants.append(value)
        value=dict(original);value.pop("clock");variants.append(value)
        for value in variants:
            stream=io.BytesIO();np.savez(stream,**value)
            with self.assertRaises(ValueError):RenewalBelief.loads(stream.getvalue())
        with self.assertRaises(ValueError):compile_profile(self.raw+b"extra")

    def test_complete_checkpoint_and_stale_component_rejections(self):
        m=self.model;state=m.initial()
        for sign in (1,1,-1,1):state,_=m.step(sign,state)
        raw=m.checkpoint(state);restored=m.restore(raw)
        self.assertEqual(m.checkpoint(restored),raw)
        for key,value in (("schema","old"),("model_id","wrong"),("runtime_id","wrong"),("cursor",3)):
            item=json.loads(raw);item[key]=value
            with self.assertRaises(ValueError):m.restore(json.dumps(item).encode())
        item=json.loads(raw);item["base"]["cursor"]-=1
        with self.assertRaises(ValueError):m.restore(json.dumps(item).encode())
        item=json.loads(raw);item.pop("log_gate")
        with self.assertRaises(ValueError):m.restore(json.dumps(item).encode())

    def test_actual_cold_process_continuation(self):
        m=self.model;state=m.initial()
        for sign in "+-++":state,_=m.step(1 if sign=="+" else -1,state)
        expected=state
        for sign in "--+":expected,_=m.step(1 if sign=="+" else -1,expected)
        with tempfile.TemporaryDirectory(prefix="renewal-cold-",dir="/tmp") as directory:
            path=Path(directory);(path/"weights.npz").write_bytes(m.dumps());(path/"state.json").write_bytes(m.checkpoint(state))
            run=subprocess.run([sys.executable,"-B","-m","tools.hcsn.renewal_belief_20261231.cold_worker",
                "--weights",str(path/"weights.npz"),"--state",str(path/"state.json"),
                "--observations=--+","--output",str(path/"continued.json")],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual((path/"continued.json").read_bytes(),m.checkpoint(expected))
            record=json.loads(run.stdout)
            self.assertEqual(record["runtime_id"],RUNTIME_ID)
            self.assertEqual(record["cursor"],7)

    def test_exact_probability_admission_rejects_hidden_f64_excess(self):
        arrays={k:v.copy() for k,v in self.model.arrays().items()}
        arrays["clock"]=np.full(128,2.**-120,dtype="<f4")
        reset,clock=arrays["reset"].astype(np.float64),arrays["clock"].astype(np.float64)
        arrays["transition"]=(np.outer(reset,clock)+np.diag(1-clock)).astype("<f4")
        self.assertEqual(float(arrays["transition"][:,0].astype(np.float64).sum()),1.)
        exact=sum(Fraction(float(x)) for x in arrays["transition"][:,0])
        self.assertEqual(exact-1,Fraction(127,2**127))
        with self.assertRaisesRegex(ValueError,"exact Fraction"):
            RenewalBelief(self.raw,**arrays)
        arrays={k:v.copy() for k,v in self.model.arrays().items()}
        arrays["reset"]=np.array([1.]+[2.**-120]*127,dtype="<f4")
        self.assertEqual(float(arrays["reset"].astype(np.float64).sum()),1.)
        with self.assertRaisesRegex(ValueError,"sum exactly"):
            RenewalBelief(self.raw,**arrays)
        arrays={k:v.copy() for k,v in self.model.arrays().items()}
        arrays["emission"][0,0]=np.nextafter(arrays["emission"][0,0],np.float32(1))
        with self.assertRaisesRegex(ValueError,"normalized emission"):
            RenewalBelief(self.raw,**arrays)

    def test_all_npy_extents_checked_before_any_array_creation(self):
        valid=self.model.dumps()
        for member,shape,dtype in (("transition.npy",(1000000000,),"<f4"),
                                   ("metadata.npy",(1000000000,),"|u1"),
                                   ("reset.npy",(128,),"<f4")):
            header=io.BytesIO()
            np.lib.format.write_array_header_1_0(header,dict(descr=dtype,fortran_order=False,shape=shape))
            rewritten=io.BytesIO()
            with zipfile.ZipFile(io.BytesIO(valid)) as original,zipfile.ZipFile(rewritten,"w") as archive:
                for name in original.namelist():
                    if name!=member:archive.writestr(name,original.read(name))
                archive.writestr(member,header.getvalue())
            with mock.patch.object(np,"frombuffer",side_effect=AssertionError("array allocation reached")):
                with self.subTest(member=member),self.assertRaisesRegex(ValueError,"extent"):
                    read_arrays(rewritten.getvalue())
        rewritten=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(valid)) as original,zipfile.ZipFile(rewritten,"w") as archive:
            for name in original.namelist():
                archive.writestr(name,original.read(name)+(b"extra" if name=="reset.npy" else b""))
        with mock.patch.object(np,"frombuffer",side_effect=AssertionError("array allocation reached")):
            with self.assertRaisesRegex(ValueError,"extent"):RenewalBelief.loads(rewritten.getvalue())

    def test_cursor_zero_requires_all_canonical_genesis_components(self):
        m=self.model;initial=m.initial()
        self.assertEqual(m.checkpoint(m.restore(m.checkpoint(initial))),m.checkpoint(initial))
        renewal=initial.log_renewal.copy();renewal[0]+=1;renewal-=np.logaddexp.reduce(renewal)
        base=initial.base.log_joint.copy();base[0,0]+=1;base-=np.logaddexp.reduce(base.ravel())
        altered=(replace(initial,log_gate=np.array([-1000.,0.])),
                 replace(initial,log_renewal=renewal),
                 replace(initial,base=replace(initial.base,log_joint=base)))
        for value in altered:
            with self.assertRaisesRegex(ValueError,"canonical genesis"):m.validate(value)
        item=json.loads(m.checkpoint(initial));item["log_gate"]=[-1000.,0.]
        with self.assertRaisesRegex(ValueError,"canonical genesis"):m.restore(json.dumps(item).encode())

    def test_state_budget_duplicates_and_lengths_before_arrays(self):
        m=self.model;raw=m.checkpoint(m.initial())
        with self.assertRaisesRegex(ValueError,"bounded immutable"):m.restore(b" "*(MAX_STATE_BYTES+1))
        with self.assertRaisesRegex(ValueError,"duplicate"):m.restore(raw[:-1]+b',"cursor":0}')
        variants=[]
        for key,value in (("log_renewal",[0.]*129),("log_gate",[0.]),("log_gate",[False,0.])):
            item=json.loads(raw);item[key]=value;variants.append(json.dumps(item).encode())
        item=json.loads(raw);item["base"]["log_joint"][0]=[0.]*3;variants.append(json.dumps(item).encode())
        with mock.patch.object(np,"ascontiguousarray",side_effect=AssertionError("array conversion reached")):
            for value in variants:
                with self.assertRaisesRegex(ValueError,"before array conversion"):m.restore(value)


if __name__=="__main__":unittest.main()
