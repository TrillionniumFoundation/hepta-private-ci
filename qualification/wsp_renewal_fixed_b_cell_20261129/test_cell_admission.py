"""Pure first-job/continuation decisions and all-parent preflight barrier."""
import hashlib
import json
import math
import unittest
from cell_admission import FITS, checked_json, initial_or_continued, may_start_parent, require_all_preflight


def previous(states=None):
    states=states or ["FINISHED","FAILED","UNKNOWN","NOT_RUN","NOT_RUN"]
    rows=[dict(fit=fit,state=state,attempt_started=state!="NOT_RUN",
        child_reaped=state!="NOT_RUN",cleanup_certain=state!="NOT_RUN",reason="BUDGET_BEFORE_START" if state=="NOT_RUN" else "")
        for fit,state in zip(FITS,states)]
    ledger=dict(job_index=1,study_identity="fixed",parents=rows)
    receipt=dict(job_index=1,study_identity="fixed",completion="NORMAL_COMPLETION",
        preflight_qualified=True,full_six_score_bit_parity_passes=160,fixed_b_exact_DPs_completed=160)
    return receipt,ledger


def packed(receipt,ledger):
    raw=json.dumps(ledger).encode();receipt=dict(receipt,attempt_ledger_sha256=hashlib.sha256(raw).hexdigest())
    rr=json.dumps(receipt).encode()
    return dict(receipt_bytes=rr,receipt_sha256=hashlib.sha256(rr).hexdigest(),
        ledger_bytes=raw,ledger_sha256=hashlib.sha256(raw).hexdigest())


class AdmissionTests(unittest.TestCase):
    def test_only_definite_unattempted_budget_suffix_can_continue(self):
        r,l=previous()
        self.assertEqual(initial_or_continued(1,"fixed"),list(FITS))
        self.assertEqual(initial_or_continued(2,"fixed",packed(r,l)),[53,71])
        self.assertNotIn(37,initial_or_continued(2,"fixed",packed(r,l)))

    def test_profile_failure_unknown_or_receipt_tamper_cannot_start_second_job(self):
        r,l=previous()
        for field,value in (("completion","UNKNOWN"),("preflight_qualified",False),
                ("full_six_score_bit_parity_passes",159),("fixed_b_exact_DPs_completed",159)):
            bad=dict(r);bad[field]=value
            with self.assertRaises(ValueError):initial_or_continued(2,"fixed",packed(bad,l))
        p=packed(r,l);p["receipt_bytes"]+=b" "
        with self.assertRaises(ValueError):initial_or_continued(2,"fixed",p)

    def test_attempted_or_nonbudget_not_run_is_never_retried(self):
        r,l=previous()
        for field,value in (("attempt_started",True),("reason","TRANSFER_FAILURE")):
            bad=json.loads(json.dumps(l));bad["parents"][3][field]=value
            with self.assertRaises(ValueError):initial_or_continued(2,"fixed",packed(r,bad))
        l["parents"][2]["child_reaped"]=False
        with self.assertRaises(ValueError):initial_or_continued(2,"fixed",packed(r,l))

    def test_no_extra_job_or_changed_identity_or_reordered_prefix(self):
        r,l=previous()
        for index in (True,1.0,2.0):
            with self.assertRaises(ValueError):initial_or_continued(index,"fixed",packed(r,l))
        for raw in (b'{"key":1,"key":2}',b'{"key":NaN}'):
            with self.assertRaises(ValueError):checked_json(raw,hashlib.sha256(raw).hexdigest())
        with self.assertRaises(ValueError):initial_or_continued(3,"fixed",packed(r,l))
        with self.assertRaises(ValueError):initial_or_continued(2,"different",packed(r,l))
        l["parents"][2],l["parents"][3]=l["parents"][3],l["parents"][2]
        with self.assertRaises(ValueError):initial_or_continued(2,"fixed",packed(r,l))
        r,l=previous(["FINISHED"]*5)
        with self.assertRaises(ValueError):initial_or_continued(2,"fixed",packed(r,l))

    def test_reserve_includes_hard_child_envelope_and_saving(self):
        self.assertTrue(may_start_parent(350.,390.))
        self.assertFalse(may_start_parent(350.000001,0.))
        self.assertFalse(may_start_parent(0.,390.000001))
        with self.assertRaises(ValueError):may_start_parent(math.nan,0.)

    def test_no_optimizer_before_all160_and_both_kinds_of_preflight(self):
        rows=[dict(fit=fit,full_six_score_bit_parity=True,exact_optimal_policy_rebuilt=True,
            records=[{}]*32) for fit in FITS]
        work=dict(full_six_score_bit_parity_passes=160,fixed_b_exact_DPs_completed=160)
        require_all_preflight(rows,work)
        for broken in (rows[:-1],list(reversed(rows))):
            with self.assertRaises(ValueError):require_all_preflight(broken,work)
        rows[-1]["exact_optimal_policy_rebuilt"]=False
        with self.assertRaises(ValueError):require_all_preflight(rows,work)


if __name__=="__main__":
    unittest.main()
