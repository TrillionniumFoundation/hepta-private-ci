"""Original saved-record binding into exact regret DP on manufactured inputs."""
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import original_adapter as A
from test_original_adapter import prepared,encoded,METHOD
import regret_saved as R
import run_saved_regret as D


def case():
    worlds,parent,old_names,old_members,original,receipt,sources=prepared()
    names={k:"53/"+v.split("/",1)[1] for k,v in old_names.items()}
    members={names[k]:old_members[v] for k,v in old_names.items()}
    system=json.loads(members[names["system"]]);system["fit"]=53
    members[names["system"]]=encoded(system)
    saved=A.audit_parent(53,parent,worlds,members,names,original,receipt,sources,METHOD,{},positive_control=True)
    raw=encoded(saved)
    expected=dict(binding=saved["binding"],original=saved["original"],filtered=saved["filtered"],
        original_member_pins=saved["original_member_pins"],original_result=A.pin(raw),
        discarded_constraint_indices=saved["discarded_rows"],retained_constraint_count=len(saved["retained_rows"]),
        retained_multiplier_sha256=saved["retained_multiplier_sha256"])
    return [53,parent,worlds,members,names,receipt,raw,saved,expected,METHOD,[1.]]


def value(row):return Fraction(int(row["numerator"]),int(row["denominator"]))


class SavedRegretControls(unittest.TestCase):
    def test_original_record_to_constrained_exact_value(self):
        work={};result=R.audit_saved(*case(),work)
        bound=result["quantitative"]
        self.assertEqual(result["status"],"STRICT_CONDITIONAL_VALUE_UPPER")
        self.assertEqual(value(bound["unconstrained_weighted_upper"]),1)
        self.assertEqual(value(bound["shared_head_value_upper"]),Fraction(.1))
        self.assertEqual(value(bound["value_loss_lower_bound"]),1-Fraction(.1))
        self.assertEqual(work["quantitative"]["forbidden_DPs_completed"],1)
        self.assertTrue(result["original_full_fraction_verified_before_quantification"])
        self.assertFalse(result["ordered_F64_evaluator_bound"])
        self.assertFalse(bound["source_authenticated"])
        self.assertFalse(result["global_value_bound_attained"])
        self.assertEqual((result["model_forwards"],result["numerical_solver_calls"],result["parameter_writes"]),(0,0,0))

    def test_original_fraction_corruption_precedes_any_quantitative_work(self):
        args=case();args[8]=copy.deepcopy(args[8])
        args[8]["original"]["lower_bound"]["numerator"]="0";work={}
        with self.assertRaises(ValueError):R.audit_saved(*args,work)
        self.assertNotIn("quantitative",work)
        self.assertNotIn("quantitative_parent_completions",work)

    def test_same_H_with_different_reward_does_not_inherit_the_original_family(self):
        args=case();args[2]=copy.deepcopy(args[2])
        args[2][0]["graph"]["terminal"][3][5]=.25;work={}
        with self.assertRaisesRegex(ValueError,"binding"):R.audit_saved(*args,work)
        self.assertNotIn("forbidden_DPs_attempted",work["quantitative"])
        self.assertNotIn("quantitative_parent_completions",work)

    def test_frozen_parent_and_once_only_guard(self):
        args=case();work={};R.audit_saved(*args,work)
        with self.assertRaisesRegex(ValueError,"one frozen"):R.audit_saved(*args,work)
        args[0]=37
        with self.assertRaisesRegex(ValueError,"one frozen"):R.audit_saved(*args,{})

    def test_draft_refuses_before_import_or_original_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw=encoded(dict(status="DRAFT_NOT_EXECUTABLE"))
            (Path(tmp)/"DRIVER_PROTOCOL.json").write_bytes(raw)
            with patch.object(D,"ROOT",Path(tmp)),patch.object(D.importlib.util,"spec_from_file_location",
                    side_effect=AssertionError("scientific import")):
                with self.assertRaisesRegex(ValueError,"DRAFT"):
                    D.execute({}, {}, hashlib.sha256(raw).hexdigest())


if __name__=="__main__":unittest.main()
