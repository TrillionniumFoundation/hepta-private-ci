"""Synthetic geometry/provenance/partial-read controls; no real array archives."""
from fractions import Fraction as F
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import uniform_adapter as adapter
import uniform_bounds as core
import uniform_exact as exact
import uniform_fixture as fixture
import uniform_io as io


class UniformAdapterControls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="uniform-synthetic-",dir="/dev/shm")
        self.root=Path(self.temp.name)

    def tearDown(self):self.temp.cleanup()

    def test_complete_three_archives_only_ten_requested_members(self):
        request,pins=fixture.build(self.root);trace={};accesses=[];original=np.load;calls=[]
        class Guard:
            def __init__(self,archive,role):self.archive=archive;self.role=role;self.files=archive.files
            def __enter__(self):return self
            def __exit__(self,*args):self.archive.close()
            def __getitem__(self,name):
                if name not in io.WANTED[self.role]:raise AssertionError("unused member decoded")
                accesses.append((self.role,name));return self.archive[name]
        def guarded(*args,**kwargs):
            role=("input","analytic","coefficients")[len(calls)];calls.append(role)
            return Guard(original(*args,**kwargs),role)
        with patch.object(io,"PINS",pins),patch.object(np,"load",side_effect=guarded):
            out=adapter.audit(request,trace=trace)
        self.assertEqual(calls,["input","analytic","coefficients"]);self.assertEqual(len(accesses),10)
        self.assertEqual({r:sorted(n for role,n in accesses if role==r) for r in calls},
                         {r:sorted(io.WANTED[r]) for r in calls})
        self.assertEqual(len(list(self.root.glob("*.npz"))),3)
        self.assertEqual(out["status"],"completed");self.assertTrue(out["post_binding_completed"])
        self.assertEqual(out["work"]["uniform_calls_completed"],1)
        self.assertEqual(out["work"]["used_array_post_identity_checks"],10)
        self.assertTrue(all(not r["all_members_decoded"] for r in out["npz_load_ledger"]))
        result=out["output"]
        self.assertEqual(exact.parse(result["candidate_energy"]),1)
        self.assertTrue(F(99,100)<exact.parse(result["stored_family_energy_lower"])<=1)
        squares={k:exact.parse(v) for k,v in result["squared_norms"].items()}
        self.assertEqual(squares,{"a0":F(1),"a1":F(0),"v":F(0),"w":F(1),"parent_body":F(0),"parent_head":F(4)})
        self.assertNotIn("endpoint_maxima_private",result)
        self.assertFalse(out["endpoint_summary"]["values_persisted_here"])
        json.dumps(trace,allow_nan=False)

    def test_production_source_pins_reject_tiny_graph_before_npz(self):
        request,_=fixture.build(self.root);trace={}
        with self.assertRaises(ValueError):adapter.audit(request,trace=trace)
        self.assertEqual(trace["npz_load_ledger"],[])
        self.assertEqual(trace["work"]["uniform_calls_attempted"],0)

    def test_real_source_three_freezes_70_files_no_arrays(self):
        roots={"original":"/workspace/scratch/9712401570d1/interval_verify/original_source",
               "global":"/workspace/scratch/9712401570d1/rank2_piecewise_global_v1",
               "strict":"/workspace/scratch/9712401570d1/rank2_optimized_strict_audit_20261231"}
        trace={"file_read_ledger":[]};bundles=[io.source_gate(k,v,trace) for k,v in roots.items()]
        self.assertEqual([len(b["hashes"]) for b in bundles],[26,26,18])
        self.assertEqual(len(trace["file_read_ledger"]),73)

    def test_inherited_witness_public_or_provenance_change_rejected_before_npz(self):
        for option in ("public_mismatch","bad_provenance","wrong_norm","wrong_u","full_domain"):
            with self.subTest(option=option):
                root=self.root/option;root.mkdir()
                request,pins=fixture.build(root,**{option:False if option=="full_domain" else True});trace={}
                with patch.object(io,"PINS",pins),self.assertRaises(ValueError):adapter.audit(request,trace=trace)
                self.assertEqual(trace["npz_load_ledger"],[])
                self.assertEqual(trace["work"]["uniform_calls_attempted"],0)

    def test_wrong_complete_gram_rejected_after_three_partial_loads(self):
        request,pins=fixture.build(self.root,wrong_gram=True);trace={}
        with patch.object(io,"PINS",pins),self.assertRaises(ValueError):adapter.audit(request,trace=trace)
        self.assertEqual(len(trace["npz_load_ledger"]),3)
        self.assertEqual(trace["work"]["geometry_calls_attempted"],1)
        self.assertEqual(trace["work"]["geometry_calls_completed"],0)
        self.assertGreater(trace["exact_geometry_trace"]["work"]["integer_products_completed"],0)
        self.assertEqual(trace["work"]["uniform_calls_attempted"],0)

    def test_wrong_w_mapping_rejected_before_original_parameter_casts(self):
        request,pins=fixture.build(self.root,wrong_head=True);trace={}
        with patch.object(io,"PINS",pins),self.assertRaises(ValueError):adapter.audit(request,trace=trace)
        self.assertEqual(trace["work"]["original_F32_casts_attempted"],0)
        self.assertEqual(sum(len(r["members_completed"]) for r in trace["npz_load_ledger"]),10)

    def test_unused_zip_member_cannot_escape_complete_roster_gate(self):
        request,pins=fixture.build(self.root,extra_npz=True);trace={}
        with patch.object(io,"PINS",pins),self.assertRaises(ValueError):adapter.audit(request,trace=trace)
        self.assertEqual(len(trace["npz_load_ledger"]),1)
        self.assertFalse(trace["npz_load_ledger"][0]["np_load_invoked"])

    def test_nonfinite_used_member_rejected_with_partial_member_trace(self):
        request,pins=fixture.build(self.root,nonfinite=True);trace={}
        with patch.object(io,"PINS",pins),self.assertRaises(ValueError):adapter.audit(request,trace=trace)
        row=trace["npz_load_ledger"][0]
        self.assertTrue(row["np_load_invoked"]);self.assertIn("head",row["members_completed"])
        self.assertFalse(row["used_identities_qualified"])

    def test_late_file_change_rejects_already_completed_uniform_math(self):
        request,pins=fixture.build(self.root);trace={};original=core.bound_family
        def mutate(*args,**kwargs):
            out=original(*args,**kwargs)
            p=Path(request["artifacts"]["coefficients"]["path"])
            with p.open("ab") as stream:stream.write(b"x")
            return out
        with patch.object(io,"PINS",pins),patch.object(core,"bound_family",side_effect=mutate),self.assertRaises(ValueError):
            adapter.audit(request,trace=trace)
        self.assertEqual(trace["work"]["uniform_calls_completed"],1)
        self.assertFalse(trace["completed"]);self.assertEqual(trace["status"],"failed")
        json.dumps(trace,allow_nan=False)

    def test_geometry_cap_keeps_partial_integer_counts(self):
        request,pins=fixture.build(self.root);trace={}
        with patch.object(io,"PINS",pins),patch.object(exact,"MAX_BITS",128),self.assertRaises(ValueError):
            adapter.audit(request,trace=trace)
        work=trace["exact_geometry_trace"]["work"]
        self.assertEqual(work["entries_attempted"],1);self.assertEqual(work["entries_completed"],0)
        self.assertGreater(work["maximum_integer_bits"],128)
        self.assertEqual(trace["work"]["uniform_calls_attempted"],0)

    def test_exact_norms_match_independent_fraction_oracle_views_and_subnormals(self):
        for dtype,small in ((np.float32,np.nextafter(np.float32(0),np.float32(1))),
                            (np.float64,np.nextafter(np.float64(0),np.float64(1)))):
            a=np.array([[0.,-0.,1.5],[-2.,small,0.125]],dtype=dtype)
            variants=[a,np.asfortranarray(a),a[:,::-1],a.T]
            for values in variants:
                trace={};exact.init_trace(trace)
                expected=sum((F(float(x))**2 for x in values.flat),F(0))
                self.assertEqual(exact.squared_norm(values,trace),expected)
                self.assertEqual(trace["work"]["entries_completed"],values.size)

    def test_full_signed_cross_gram_matches_independent_vector_dot(self):
        arrays={"a0":np.array([1.,-2.,0.5]),"a1":np.array([-0.25,3.,1.]),
                "v":np.array([2.,0.125,-1.]),"w":np.array([-0.5,1.25])}
        trace={};exact.init_trace(trace);gram,c=exact.gram_and_w(arrays,trace)
        values=[arrays[k] for k in ("a0","a1","v")]
        expected=[[sum((F(float(x))*F(float(y)) for x,y in zip(a,b)),F(0)) for b in values] for a in values]
        self.assertEqual(gram,expected);self.assertLess(gram[0][1],0)
        self.assertEqual(c,sum((F(float(x))**2 for x in arrays["w"]),F(0)))

    def test_canonical_fraction_json_and_trace_reuse_gates(self):
        for r in ({"numerator_hex":"0x2","denominator_hex":"0x2"},
                  {"numerator_hex":"0x1","denominator_hex":"-0x1"},
                  {"numerator_hex":"0x01","denominator_hex":"0x1"}):
            with self.assertRaises(ValueError):exact.parse(r)
        with self.assertRaises(ValueError):io.decode_json(b'{"x":1,"x":2}')
        trace={"keep":1}
        with self.assertRaises(ValueError):adapter.audit({},trace=trace)
        self.assertEqual(trace,{"keep":1})


if __name__=="__main__":unittest.main(verbosity=2)
