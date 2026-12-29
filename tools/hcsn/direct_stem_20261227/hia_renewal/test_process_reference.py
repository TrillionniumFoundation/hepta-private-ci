"""Complete recorded-data controls; no reference trajectory or residual is recomputed."""
from contextlib import ExitStack
import copy
from fractions import Fraction as F
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from . import native_renewal
from . import state_router as router
from . import state_router_oracle as oracle
from .native_renewal import QualificationError, durable_json, exception_record
from .process_owner import ParallelContract
from .process_identity import IdentityMap
from .process_reference import (BoundReference, ARCHIVE_BYTES, ARCHIVE_SHA, archive_files, box)
from .qualify_edit_admission import IntegerReference, plain


class ReferenceDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[4]
        cls.archive = Path(os.environ["HEPTA_PROCESS_REFERENCE_ARCHIVE"])
        original, preparations = router.prepare, []
        def prepare(*args, **kwargs):
            preparations.append(args)
            return original(*args, **kwargs)
        with patch.object(router, "prepare", side_effect=prepare):
            cls.contract = ParallelContract("atomic_batch")
        cls.preparations = preparations
        cls.guarded_calls = []
        def forbidden(*args, **kwargs):
            cls.guarded_calls.append("forbidden evaluator was attempted")
            raise AssertionError("reference loading must not compute a Cell or exponential")
        with ExitStack() as stack:
            for obj,name in ((router,"prepared_version"),(router,"prepare"),(router,"evaluate"),
                    (router,"probability_word"),(router,"exp_bounds"),(oracle,"probability"),
                    (oracle,"negative_exponential"),(native_renewal,"exact_integer_step"),
                    (native_renewal.NativeRenewal,"__init__"),(IntegerReference,"step")):
                stack.enter_context(patch.object(obj,name,side_effect=forbidden))
            cls.reference = BoundReference(cls.archive,cls.root,cls.contract)
            cls.identities = IdentityMap(cls.reference.trace,cls.contract)
            cls.fixture = cls.identities.comparison_fixture()
            cls.comparison = cls.identities.compare(cls.fixture,scope="data_control")

    def setUp(self):
        self.temporary = None
        root = os.environ.get("HEPTA_PROCESS_REFERENCE_CASES")
        if root:
            self.directory = Path(root)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(native_FFI_calls=0,reference_Cell_evaluations=0,
            new_fixed_point_local_evaluations=0,processes_spawned=0,
            guarded_evaluation_attempts=list(self.guarded_calls),
            initial_profile_preparations_outside_reference_loading=len(self.preparations),
            semantic_fixture_is_transformed_recorded_data=True)

    def tearDown(self):
        durable_json(self.directory/"CASE.json",plain(self.evidence))
        if self.temporary is not None:
            self.temporary.cleanup()

    def reject_comparison(self, mutation, reason):
        actual = copy.deepcopy(self.fixture)
        mutation(actual)
        with self.assertRaisesRegex(QualificationError,reason) as caught:
            self.identities.compare(actual,scope="data_control")
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_complete_reference_and_65_plus_two_identity_bijection(self):
        self.assertEqual(self.guarded_calls,[])
        self.assertEqual(len(self.preparations),4)
        self.assertEqual(len(self.reference.trace["entries"]),388)
        self.assertEqual(len(self.identities.old_to_new),67)
        self.assertEqual(len(set(self.identities.old_to_new.values())),67)
        self.assertEqual(len(self.reference.points.boxes),2)
        self.assertTrue(self.comparison["all_values_equal_after_typed_identity_mapping"])
        self.assertFalse(self.comparison["raw_JSON_bytes_claimed_equal"])
        self.evidence.update(reference=self.reference.summary(),comparison=self.comparison)

    def test_unknown_separate_candidate_is_rejected(self):
        def mutate(trace):
            trace["entries"][0]["data"]["second"]["candidate_identity"] = "0"*64
        self.reject_comparison(mutate,"unknown typed function reference")

    def test_full_version_fields_cannot_be_hidden_by_identity_replacement(self):
        def mutate(trace):
            version = next(item for item in trace["entries"] if item["kind"]=="version")
            version["data"]["fields"]["parameters"]["coefficients"][0][0] += 1
        self.reject_comparison(mutate,"actual full version fields differ")

    def test_numeric_state_word_mismatch_is_not_normalized(self):
        def mutate(trace):
            transition = next(item for item in trace["entries"] if item["kind"]=="transition")
            transition["data"]["next_state"][0] += 1
        self.reject_comparison(mutate,"complete semantic comparison differs")

    def test_extra_identity_like_text_field_is_not_rewritten_or_dropped(self):
        def mutate(trace):
            trace["entries"][0]["data"]["identity_like_note"] = self.identities.old_contract
        self.reject_comparison(mutate,"complete semantic comparison differs")

    def test_retained_radius_must_equal_exact_residual_divided_by_gap(self):
        retained = plain(next(iter(self.reference.points.boxes.values())))
        retained["radius"] = plain(F(retained["radius"])+F(1,10**9))
        with self.assertRaisesRegex(ArithmeticError,"fixed_point_residual_consistency") as caught:
            box(retained)
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_actual_archive_byte_change_is_rejected_before_reuse(self):
        with self.archive.open("rb") as handle:
            original = handle.read(ARCHIVE_BYTES+1)
        self.assertEqual(len(original),ARCHIVE_BYTES)
        self.assertEqual(hashlib.sha256(original).hexdigest(),ARCHIVE_SHA)
        changed = bytearray(original)
        changed[-1] ^= 1
        path = self.directory/"CHANGED_REFERENCE.zip"
        path.write_bytes(changed)
        with self.assertRaisesRegex(QualificationError,"reference frozen bytes differ") as caught:
            archive_files(path)
        self.evidence.update(expected_refusal=exception_record(caught.exception),
            changed_archive_bytes=len(changed),changed_sha256=hashlib.sha256(changed).hexdigest())

    def test_changed_scientific_source_prevents_reference_reuse(self):
        root = self.directory/"changed_source"
        root.mkdir()
        for name in self.reference.source_inventory:
            target = root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(self.root/name,target)
        changed = root/"tools/hcsn/direct_stem_20261227/hia_renewal/state_router.py"
        with changed.open("ab") as handle:
            handle.write(b"\n# development mutation\n")
        with self.assertRaisesRegex(QualificationError,"reference file size or identity") as caught:
            BoundReference(self.archive,root,self.contract)
        self.evidence.update(expected_refusal=exception_record(caught.exception),
            changed_scientific_source=str(changed.relative_to(root)))


if __name__=="__main__":
    unittest.main()
