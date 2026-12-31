"""HOST synthetic qualification; no real episode or phone success is claimed."""
import copy
import argparse
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(add_help=False)
parser.add_argument("--baseline",type=Path,default=ROOT.parent/"candidates/020/renewal_phone_readout/masked-readout-r2/source/masked_readout.py")
options,remaining=parser.parse_known_args()
sys.path.insert(0,str(ROOT/"source"))
import masked_readout as m
from checked_edit import propose_edit


def vector(*pairs):
    x=[0.0]*71
    for j,v in pairs:x[j]=v
    return x


def case(rows=None):
    before=[[0.0]*71 for _ in range(28)]
    before[0][0]=-0.0
    before[21][3]=0.375
    before[22][4]=0.25
    x=rows or [vector((i,1.0)) for i in range(3)]
    x=copy.deepcopy(x)+[vector((3,1.0))]
    y=[[None]*28 for _ in x];mask=[[False]*28 for _ in x]
    protection=[[True]*28 for _ in x]
    for i in range(len(x)-1):
        y[i][21]=1.0;mask[i][21]=True;protection[i][21]=False
    heldout=[{"episode_id":"heldout-not-used-in-solve",
      "features":vector((0,.2),(1,.3),(2,.5),(4,1.0)),
      "expected_head":21,"candidate_heads":[20,21,22,23],
      "minimum_score":.9,"minimum_margin":.5,"protected_heads":[22,23,0]}]
    return m.as_f32(before)[1],x,y,mask,protection,{
      "training_episode_ids":["train"]*(len(x)-1)+["retention"],"validation":heldout,
      "max_stored_update_norm":1000000.0}


def run(c,**kwargs):
    return propose_edit(*c[:5],**{**c[5],**kwargs})


class MultiExampleEdit(unittest.TestCase):
    def reject(self,c,code,**kwargs):
        original=copy.deepcopy(c)
        raw,report=run(c,**kwargs)
        self.assertFalse(report["accepted"])
        self.assertEqual(report["rejection_code"],code)
        self.assertEqual(raw,c[0])
        self.assertEqual(c,original)
        self.assertEqual(report["selected_sha256"],report["original_sha256"])
        self.assertTrue(report["original_preserved_on_rejection"])
        return report

    def test_three_targets_change_real_stored_bytes_and_retain_other_heads(self):
        c=case();snapshot=copy.deepcopy(c);raw,report=run(c)
        self.assertTrue(report["accepted"])
        self.assertNotEqual(raw,c[0])
        self.assertEqual(c,snapshot)
        values=struct.unpack("<1988f",raw)
        self.assertTrue(all(math.isfinite(v) for v in values))
        self.assertEqual(struct.pack("<1988f",*values),raw)
        for h in range(28):
            if h!=21:self.assertEqual(raw[h*284:(h+1)*284],c[0][h*284:(h+1)*284])
        self.assertEqual(values[21*71+3],.375)
        self.assertEqual(report["fit"]["head_reports"][0]["target_count"],3)
        self.assertTrue(report["heldout"][0]["action_pass"])
        self.assertEqual(report["heldout"][0]["max_protected_score_delta"],0.0)
        self.assertFalse(report["business_adoption_allowed"])

    def test_duplicate_consistent_targets_are_admitted_at_rank_one(self):
        c=case([vector((0,1))]*3)
        c[5]["validation"][0]["features"]=vector((0,1),(4,1))
        raw,r=run(c);self.assertTrue(r["accepted"])
        spectrum=r["fit"]["head_reports"][0]["projected_design"]
        self.assertEqual(spectrum["identifiable_rank"],1)
        self.assertTrue(spectrum["condition_unbounded"])
        self.assertNotEqual(raw,c[0])

    def test_inconsistent_positive_targets_retain_exact_original(self):
        r=self.reject(case([vector((0,i)) for i in (1,2,3)]),"LOCAL_F32_FIT_OR_PROTECTION_FAILED")
        self.assertGreater(r["fit"]["f32"]["max_target_residual"],.1)

    def test_protection_collision_rejects_without_leaking_candidate(self):
        c=case();c[1][-1]=c[1][0].copy()
        self.reject(c,"LOCAL_F32_FIT_OR_PROTECTION_FAILED")

    def test_heldout_action_failure_is_not_fit_data(self):
        c=case();c[5]["validation"][0]["expected_head"]=22
        r=self.reject(c,"HELDOUT_ACTION_FAILED")
        self.assertTrue(r["fit"]["f32_local_fit_pass"])
        self.assertEqual(r["heldout_rows_used_for_fit"],0)
        self.assertNotEqual(r["candidate_sha256"],r["original_sha256"])

    def test_heldout_score_protection_can_veto_a_good_fit(self):
        c=case();c[5]["validation"][0]["protected_heads"].append(21)
        self.reject(c,"HELDOUT_PROTECTION_FAILED")

    def test_overlap_and_absent_validation_reject_before_solving(self):
        c=case();c[5]["validation"][0]["episode_id"]="train"
        r=self.reject(c,"HELDOUT_EPISODE_OVERLAPS_TRAINING")
        self.assertIsNone(r["candidate_sha256"])
        c=case();c[5]["validation"]=[]
        self.reject(c,"BOUNDED_HELDOUT_VALIDATION_REQUIRED")

    def test_invalid_masks_and_nonfinite_inputs_preserve_source(self):
        c=case();c[3][0][21]=1
        self.reject(c,"EXACT_BOOLEAN_MASK")
        c=case();c[1][0][0]=float("inf")
        self.reject(c,"FEATURE_ROWS71")
        c=case();c[2][0][21]=0.0
        self.reject(c,"ONLY_VERIFIED_POSITIVE_ACTION_COORDINATES")

    def test_unrepresentable_f32_candidate_preserves_source(self):
        c=case([vector((i,1e-40)) for i in range(3)])
        self.reject(c,"F32_WEIGHTS_UNREPRESENTABLE",ridge=1e-100)

    def test_f32_protection_rechecked_after_rounding(self):
        p=vector((0,1),(1,math.sqrt(2)))
        x=vector((0,1+1e-6*math.sqrt(2)),(1,math.sqrt(2)-1e-6))
        c=case([x]*3);c[1][-1]=p
        r=self.reject(c,"LOCAL_F32_FIT_OR_PROTECTION_FAILED",ridge=1e-20)
        self.assertGreater(r["fit"]["f32"]["max_protected_output_delta"],m.PROTECTION_ATOL)

    def test_more_targets_than_free_columns_use_bounded_svd(self):
        rng=np.random.default_rng(81273)
        rows=[]
        columns=[j for j in m.FREE_COLUMNS if j not in (3,70)]
        for v in rng.normal(0,.1,size=(96,len(columns))):
            x=vector((70,1.0))
            for j,z in zip(columns,v):x[j]=float(z)
            rows.append(x)
        c=case(rows)
        c[5]["validation"][0]["features"]=vector((70,1),(4,1))
        raw,r=run(c);self.assertTrue(r["accepted"])
        self.assertEqual(r["fit"]["head_reports"][0]["target_count"],96)
        self.assertLessEqual(len(r["fit"]["head_reports"][0]["projected_design"]["singular_values"]),69)
        self.assertNotEqual(raw,c[0])

    def test_svd_delta_matches_independent_augmented_least_squares(self):
        rng=np.random.default_rng(4427)
        rows=[]
        for v in rng.normal(size=(12,5)):
            rows.append(vector((0,1),*((j+5,float(z)) for j,z in enumerate(v))))
        c=case(rows);before=list(struct.unpack("<1988f",c[0]))
        before=[before[i*71:(i+1)*71] for i in range(28)]
        after,raw,r=m.masked_edit(before,*c[1:5])
        x=np.asarray([[v[j] for j in m.FREE_COLUMNS] for v in rows])
        x[:,3]=0.0
        oracle=np.linalg.lstsq(np.vstack((x,math.sqrt(m.RIDGE)*np.eye(69))),
            np.concatenate((np.ones(len(rows)),np.zeros(69))),rcond=None)[0]
        actual=np.asarray([after[21][j]-before[21][j] for j in m.FREE_COLUMNS])
        self.assertLess(float(np.max(np.abs(actual-oracle))),2e-7)
        self.assertTrue(r["f32_local_fit_pass"])

    def test_frozen_one_two_target_bytes_unchanged(self):
        spec=importlib.util.spec_from_file_location("original_r2",options.baseline)
        old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
        for n in (1,2):
            c=case([vector((i,1)) for i in range(n)])
            before=list(struct.unpack("<1988f",c[0]));before=[before[i*71:(i+1)*71] for i in range(28)]
            a,raw_a,unused=old.masked_edit(before,*c[1:5])
            b,raw_b,unused=m.masked_edit(before,*c[1:5])
            self.assertEqual((a,raw_a),(b,raw_b))

    def test_protection_capacity_exhaustion_preserves_source(self):
        c=case()
        for j in m.FREE_COLUMNS:
            c[1].append(vector((j,1)))
            c[2].append([None]*28);c[3].append([False]*28);c[4].append([True]*28)
            c[5]["training_episode_ids"].append("retention")
        self.reject(c,"LOCAL_F32_FIT_OR_PROTECTION_FAILED")


if __name__=="__main__":
    unittest.main(argv=[sys.argv[0]]+remaining,verbosity=2)
