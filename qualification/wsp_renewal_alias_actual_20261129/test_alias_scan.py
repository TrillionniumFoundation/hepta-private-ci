"""Synthetic source/collision controls; no original model or study execution."""
import copy
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import alias_scan
from test_representation_alias import inputs,root_choice


class AliasScanTests(unittest.TestCase):
    def test_no_duplicate_skips_every_exact_dp(self):
        gs=[root_choice([1.,0.]),root_choice([0.,1.])]
        hs,bs=inputs(gs)
        for w,rows in enumerate(hs):
            for n,row in enumerate(rows):row[0]=(w*3+n+1)/16
        work={}
        with patch.object(alias_scan.alias,"diagnose",side_effect=AssertionError("unexpected DP")):
            got=alias_scan.diagnose_family(gs,hs,bs,work)
        self.assertEqual(got["status"],"NO_ALIAS_CANDIDATE")
        self.assertEqual(got["census"]["full417"]["collision_pairs"],0)
        self.assertNotIn("diagnose",work)
        self.assertFalse(got["representation_completeness_proved"])

    def test_real_conflict_is_replayed_and_census_is_complete(self):
        gs=[root_choice([1.,0.]),root_choice([0.,1.])]
        hs,bs=inputs(gs);work={}
        got=alias_scan.diagnose_family(gs,hs,bs,work)
        self.assertEqual(got["status"],"CONDITIONAL_ALIAS_OBSTRUCTION")
        self.assertEqual(got["census"]["H49"]["rows"],6)
        self.assertEqual(got["census"]["H49"]["collision_pairs"],15)
        self.assertEqual(got["census"]["full417"]["collision_pairs"],7)
        self.assertEqual(work["diagnose"]["exact_bellman_DPs"],2)
        self.assertEqual(work["verify"]["exact_bellman_DPs"],2)
        self.assertEqual(work["complete_replays_completed"],1)
        self.assertFalse(got["certificate"]["source_authenticated"])

    def test_signed_zero_is_a_distinct_complete_hidden_word(self):
        gs=[root_choice([1.,0.])]
        hs,bs=inputs(gs);hs[0][1][0]=-0.;hs[0][2][0]=.5
        got=alias_scan.census(gs,hs,bs,{},lambda:None)
        self.assertEqual(got["H49"]["distinct_groups"],3)
        self.assertEqual(got["full417"]["collision_pairs"],0)

    def test_fixed_scores_and_masks_keep_distinct_groups(self):
        gs=[root_choice([1.,0.])]
        hs,bs=inputs(gs);bs[0][2]=[0.,-.5,.5]
        got=alias_scan.census(gs,hs,bs,{},lambda:None)
        self.assertEqual(got["H49"]["collision_pairs"],3)
        self.assertEqual(got["full417"]["collision_pairs"],0)

    def test_interrupted_census_retains_completed_prefix(self):
        gs=[root_choice([1.,0.])];hs,bs=inputs(gs);work={}
        def budget():
            if work.get("census_rows_completed",0)>=2:raise TimeoutError("original cap")
        with self.assertRaises(TimeoutError):
            alias_scan.diagnose_family(gs,hs,bs,work,budget)
        self.assertEqual(work["census_rows_completed"],2)
        self.assertNotIn("formal_diagnoses_attempted",work)

    def test_archive_pin_refuses_before_decoding(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"scores.npz";p.write_bytes(b"bad")
            with patch.object(alias_scan.np,"load",side_effect=AssertionError("decode before SHA")):
                with self.assertRaises(ValueError):
                    alias_scan.original_scores(p,"0"*64,[],{},lambda:None)

    def test_actual_array_bytes_and_bank_pin_required(self):
        a=np.arange(12,dtype="<f8").reshape(2,6)/16
        stream=io.BytesIO();np.savez_compressed(stream,**{"7/original_belief":a})
        raw=stream.getvalue();expected=[dict(world_index=7,rows=2,
            score_sha256=hashlib.sha256(a.tobytes()).hexdigest())]
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"scores.npz";p.write_bytes(raw);work={}
            result=alias_scan.original_scores(p,hashlib.sha256(raw).hexdigest(),expected,work,lambda:None)
            self.assertEqual(result[7].tobytes(),a.tobytes())
            self.assertEqual(work["original_score_rows_verified"],2)
            corrupt=copy.deepcopy(expected);corrupt[0]["score_sha256"]="0"*64
            with self.assertRaises(ValueError):
                alias_scan.original_scores(p,hashlib.sha256(raw).hexdigest(),corrupt,{},lambda:None)


if __name__=="__main__":
    unittest.main()
