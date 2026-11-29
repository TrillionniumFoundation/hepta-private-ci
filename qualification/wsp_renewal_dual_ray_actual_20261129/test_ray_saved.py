"""Manufactured identity-chain controls; no original checkpoint or graph."""
import copy
from fractions import Fraction
import io
import json
import unittest
import numpy as np
import ray_saved as rs
import safe_q

METHOD="1"*64


def npz(**arrays):
    stream=io.BytesIO();np.savez(stream,**arrays);return stream.getvalue()


def pin(raw):
    return dict(bytes=len(raw),sha256=rs.digest(raw))


def fixture(fit=37):
    parent=np.zeros((4,49),dtype="<f8")
    h=np.zeros((2,49),dtype="<f8");h[:,48]=1;h[0,0]=1;h[1,0]=-0.0
    identities=[dict(world_index=0,node=i,winner=i+1,rival=0,strict_tie_margin_required=True) for i in range(2)]
    matrix=rs.rebuild(identities,{0:h},{},lambda:None)
    lam=np.full(2,.25,dtype="<f8");rhs=np.ones(2,dtype="<f8")
    retained=lam.copy()
    if fit!=53:retained[1]=0
    original=rs.proof(safe_q.exact_dual(matrix,rhs,lam,parent[:3],{},lambda:None))
    filtered=rs.proof(safe_q.exact_dual(matrix,rhs,retained,parent[:3],{},lambda:None))
    binding=dict(matrix_sha256=rs.array_hash(matrix),outer_rhs_sha256=rs.array_hash(rhs),
        multiplier_sha256=rs.array_hash(lam),row_identity_sha256=rs.digest(rs.canonical(identities)),
        rows=2,family_sha256="2"*64,source_sha256={"original":"3"*64})
    kept=[0,1] if fit==53 else [0];discarded=[] if fit==53 else [1]
    saved=dict(binding=binding,original=original,filtered=filtered,retained_rows=kept,discarded_rows=discarded,
        retained_multiplier_sha256=rs.array_hash(retained),positive_control_passed=True if fit==53 else None,
        classified_nodes=[dict(world_index=0,node=i,unique_optimal_action=True,
            minimum_hitting_mass={"numerator":"1" if i in kept else "0","denominator":"1"},
            action_necessary=i in kept) for i in range(2)])
    return dict(fit=fit,parent=parent,hidden={0:h},identities=identities,binding=binding,
        lam=lam,rhs=rhs,original=original,filtered=filtered,saved=saved)


def call(data,work):
    fit,parent=data["fit"],data["parent"]
    raw=dict(rhs=npz(inner=data["rhs"],outer=data["rhs"]),
        vectors=npz(point=np.zeros(147,dtype="<f8"),multipliers=data["lam"]))
    system=dict(fit=fit,dimensions=147,rows=2,method_sha256=METHOD,
        parent_head_sha256=rs.array_hash(parent),rhs_archive=pin(raw["rhs"]),
        identities=data["identities"],matrix_sha256=data["binding"]["matrix_sha256"],
        inner_rhs_sha256=rs.array_hash(data["rhs"]),outer_rhs_sha256=rs.array_hash(data["rhs"]))
    old=dict(status="EXACT_OUTER_CELL_EXCLUDED",candidate_created=False,certificate=data["original"],
        work={"solvers":{"inner":{"returned_vectors_artifact":pin(raw["vectors"]),
                                 "outer_bound":data["original"]}}})
    raw.update(system=rs.canonical(system),result=rs.canonical(old),bound=rs.canonical(data["original"]))
    necessary=rs.canonical(data["saved"])
    expected=dict(original_member_pins={key:pin(value) for key,value in raw.items()},
        original_result=pin(necessary),binding=data["binding"],original=data["original"],
        filtered=data["filtered"],discarded_constraint_indices=data["saved"]["discarded_rows"],
        retained_constraint_count=len(data["saved"]["retained_rows"]),
        retained_multiplier_sha256=data["saved"]["retained_multiplier_sha256"])
    old_parent=dict(phase_qualified=True,raw_result_sha256=rs.digest(raw["result"]),raw_result=old)
    return rs.audit_saved(fit,parent,data["hidden"],raw,{key:key for key in raw},
        old_parent,necessary,data["saved"],expected,METHOD,work)


class SavedRayControls(unittest.TestCase):
    def test_complete_saved_filter_and_positive_control(self):
        for fit in (37,53):
            work={};result=call(fixture(fit),work)
            self.assertEqual(result["status"],"JOINT_ALL_GRAPH_UPPER_EXCLUDED_BY_FIXED_RAY")
            self.assertEqual(result["retained_rows"],[0,1] if fit==53 else [0])
            self.assertEqual((work["original_fraction_checks_completed"],
                              work["ray"]["ray_audits_completed"]),(1,1))
            self.assertFalse(result["source_authenticated"])
            self.assertEqual((result["new_Bellman_DPs"],result["new_model_forwards"],
                              result["new_numerical_solves"]),(0,0,0))

    def test_wrong_consistent_saved_full_fraction_rejected_before_ray(self):
        data=fixture();fake=copy.deepcopy(data["original"])
        fake["lower_bound"]={"numerator":"1","denominator":"1"}
        data["original"]=fake;data["saved"]["original"]=fake
        work={}
        with self.assertRaisesRegex(ValueError,"exact full L/ball"):
            call(data,work)
        self.assertEqual(work.get("original_fraction_checks_completed",0),0)
        self.assertNotIn("ray",work)

    def test_signed_zero_original_matrix_identity_is_not_numeric_equality(self):
        data=fixture();data["hidden"][0][1,0]=0.0;work={}
        with self.assertRaisesRegex(ValueError,"reconstructed matrix"):
            call(data,work)
        self.assertNotIn("original_exact_dual",work)
        self.assertNotIn("ray",work)

    def test_retained_classification_tamper_stops_before_ray(self):
        data=fixture()
        data["saved"]["classified_nodes"][0]["action_necessary"]=False
        work={}
        with self.assertRaisesRegex(ValueError,"classification/filter"):
            call(data,work)
        self.assertEqual(work["original_fraction_checks_completed"],1)
        self.assertNotIn("ray",work)


if __name__=="__main__":unittest.main()
