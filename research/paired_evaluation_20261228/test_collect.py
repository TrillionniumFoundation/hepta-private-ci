"""Purely synthetic in-memory sidecars. Ledger files live only in temporary test directories."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import json
import sys
import unittest

import collect as C
from synthetic import Case,H,T,token,results


class Adapter(unittest.TestCase):
    def fixture(self,*a,**kw):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        case=Case(d.name,*a,**kw)
        self.addCleanup(lambda:case.db.db.close())
        return case

    def rejected(self,c,field):
        s,b=c.inspect()
        self.assertIsNone(b)
        self.assertFalse(s["book_available"])
        self.assertIn(field,"|".join(s["defects"]))

    def test_streams_reordered(self):
        for family in ("wsp","worker"):
            c=self.fixture(family,mixed=True)
            s=c.streams()
            s["costs"].reverse()
            s["assessments"].reverse()
            self.assertEqual(C.assemble(s),c.records)

    def test_missing_ack_lane_entry(self):
        s=self.fixture().streams()
        s["acknowledgments"].pop()
        with self.assertRaisesRegex(C.Issue,"streams.ack.*missing"):
            C.assemble(s)

    def test_duplicate_run(self):
        s=self.fixture().streams()
        s["runs"].append(s["runs"][0])
        with self.assertRaisesRegex(C.Issue,"duplicate"):
            C.assemble(s)

    def test_separate_authorization(self):
        c=self.fixture()
        del c.policy["authorization_sha"]
        self.rejected(c,"authorization.authorization_sha.missing")

    def test_role_separation(self):
        c=self.fixture()
        c.policy["operator_sha"]=c.policy["witness_sha"]
        self.rejected(c,"separate_parties_required")

    def test_late_contract(self):
        c=self.fixture()
        c.policy["authorized_at"]=c.plan["clusters"][0]["opens"]
        self.rejected(c,"authorization.authorized_at")

    def test_expired_observation_authority(self):
        c=self.fixture()
        c.policy["valid_through"]=c.plan["clusters"][-1]["due"]
        c.policy_pin=H(c.policy)
        c.review["policy_sha"]=c.policy_pin
        c.finish()
        self.rejected(c,"review.closed_at")

    def test_clock_proof_missing(self):
        c=self.fixture()
        del c.review["clock_receipt_sha"]
        self.rejected(c,"review.clock_receipt_sha.missing")

    def test_external_pins_required(self):
        c=self.fixture()
        c.review_pin=None
        self.rejected(c,"review.external_pin.digest_required")
        c.policy_pin=None
        self.rejected(c,"authorization.external_pin.digest_required")

    def test_close_at_deadline_held(self):
        c=self.fixture()
        c.review["closed_at"]=c.plan["clusters"][-1]["due"]
        c.finish()
        self.rejected(c,"review.closed_at")

    def test_no_unmeasured_cluster_default(self):
        c=self.fixture()
        del c.get()["cluster"]
        c.finish()
        self.rejected(c,".cluster.missing_or_invalid")

    def test_absent_must_be_observed(self):
        c=self.fixture()
        c.records.pop()
        c.finish()
        self.rejected(c,"undeclared_disposition")

    def test_binding_task_failure(self):
        c=self.fixture()
        c.get()["task_sha"]=token("different")
        c.finish()
        self.rejected(c,"task_sha.missing_or_different")

    def test_time_required(self):
        c=self.fixture()
        del c.get()["run"]["started_at"]
        c.finish()
        self.rejected(c,".run.started_at.missing")

    def test_assessment_not_later_than_ack(self):
        c=self.fixture()
        item=c.get()
        item["score"]["scored_at"]=item["ack"]["ack_at"]+1
        item["ack"]["payload_sha"]=H({k:v for k,v in item.items() if k!="ack"})
        c.finish()
        self.rejected(c,".ack.ack_at")

    def test_no_cost_defaults(self):
        c=self.fixture()
        del c.get()["costs"]["transfer"]
        c.finish()
        self.rejected(c,"costs.transfer.missing")

    def test_explicit_zero_allocations_still_needed(self):
        c=self.fixture()
        c.invoices["lines"][2]["allocations"].pop()
        c.finish()
        self.rejected(c,"transfer.no_allocation_record")

    def test_total_not_conserved(self):
        c=self.fixture()
        c.invoices["lines"][0]["units"]+=1
        c.finish()
        self.rejected(c,"nonconserving")

    def test_duplicate_debit(self):
        c=self.fixture()
        c.invoices["lines"].append(c.invoices["lines"][0])
        c.finish()
        self.rejected(c,"debit_sha.reused")

    def test_mixed_units(self):
        c=self.fixture()
        c.invoices["unit"]="USD_MICRO"
        c.finish()
        self.rejected(c,"invoices.unit.different")

    def test_retention_is_required_for_success(self):
        c=self.fixture()
        del c.get()["score"]["retention_bps"]
        c.finish()
        self.rejected(c,"score.retention_bps.missing")

    def test_ack_missing_field_is_not_null(self):
        c=self.fixture()
        del c.get()["ack"]
        c.finish()
        self.rejected(c,"ack.missing")

    def test_ack_proof_is_required(self):
        c=self.fixture()
        del c.get()["ack"]["proof_sha"]
        c.finish()
        self.rejected(c,"ack.proof_sha.missing")

    def test_complete_book_matches_original_native(self):
        c=self.fixture()
        s,book=c.inspect()
        self.assertEqual(set(book["rows"][0]),set(T.ROW_KEYS.split()))
        self.assertEqual(len(T.receipt_map(c.plan,book,c.pin,c.now)),128)
        self.assertEqual(s["observed_costs"],dict(training=128,inference=256,evaluation=128,transfer=0))
        original=deepcopy(book)
        result=c.db.close(c.pin,book)
        self.assertEqual(original,book)
        self.assertEqual(result,c.db.replay(c.pin))
        self.assertEqual(result["book_sha"],s["book_sha"])
        self.assertFalse(result["automatic_upgrade"])
        self.assertEqual(result["required_wins"],14)
        self.assertTrue(all(t["screen_pass"] and t["wins"]==16 for t in result["by_candidate"].values()))

    def test_mixed_keeps_native_denominators(self):
        for family in ("wsp","worker"):
            c=self.fixture(family,mixed=True)
            s,r=c.conclude()
            self.assertEqual((s["scheduled"],s["validated_rows"]),(128,127))
            self.assertEqual(s["counts"],dict(failed=1,absent=1,late=2,unacknowledged=1,ack_by_due=124,successful=126))
            self.assertEqual(s["observed_costs"],dict(training=127,inference=254,evaluation=127,transfer=8))
            for candidate in c.candidates:
                arm=r["by_candidate"][candidate]
                self.assertEqual(len(arm["pairs"]),16)
                self.assertFalse(arm["screen_pass"])
                if candidate==c.challenger:
                    self.assertEqual((arm["wins"],arm["returned"],arm["timely"]),(8,15,11))
                    self.assertEqual(arm["reason_counts"]["late"],2)
                else:
                    self.assertEqual(arm["wins"],15)
                    self.assertTrue(arm["count_threshold_met"])
                    self.assertEqual(arm["blocked"],["incomplete"])

    def test_failure_and_unacknowledged_preserved(self):
        c=self.fixture(mixed=True)
        _,book=c.inspect()
        rows=T.receipt_map(c.plan,book,c.pin,c.now)
        failed=rows[c.plan["clusters"][1]["id"],c.challenger]
        self.assertEqual((failed["quality"],failed["retention_bps"],failed["status"]),(None,None,"failed"))
        self.assertEqual(sum(failed["costs"].values()),4)
        self.assertIsNone(rows[c.plan["clusters"][3]["id"],c.challenger]["ack_at"])

    def test_no_old_data_registration(self):
        c=self.fixture()
        c.frozen["plan"]["clusters"][0]["source_sha"]=T.EXPOSED
        c.pin=H(c.frozen)
        self.rejected(c,"previously exposed dataset")

    def test_projection_material_held(self):
        c=self.fixture()
        c.get()["run"]["origin"]["record_sha"]=C.REFERENCE["archive"]["panel.json"]
        c.finish()
        self.rejected(c,"historical_material")

    def test_published_fields_are_not_receipts(self):
        c=self.fixture()
        c.records=[dict(schema="hepta.root-scope.actual-world.v3",index=0),
                   dict(schema="hepta.worker.frozen-model-prospective-replay-evaluation.v1",rows_total=214)]
        c.finish()
        self.rejected(c,"cluster.missing_or_invalid")

    def test_worker_order(self):
        c=self.fixture("worker")
        c.get()["run"]["origin"]["label_sequence"]=0
        c.finish()
        self.rejected(c,"origin.label_sequence")

    def test_wsp_repeat_must_not_be_treated_as_fresh(self):
        c=self.fixture()
        c.get()["run"]["origin"]["duplicate_retained"]=True
        c.finish()
        self.rejected(c,"origin.duplicate_retained")

    def test_original_ledger_rejects_reclosure(self):
        c=self.fixture()
        _,book=c.inspect()
        c.conclude()
        with self.assertRaisesRegex(C.Issue,"already_closed"):
            C.frozen_trial(c.path,c.pin)
        with self.assertRaisesRegex(ValueError,"already closed"):
            c.db.close(c.pin,book)

    def test_native_reused_receipt_across_generations(self):
        with TemporaryDirectory() as tmp:
            first=Case(tmp)
            _,a=first.inspect()
            first.conclude()
            first.db.db.close()
            nxt=Case(tmp,generation=2)
            try:
                _,b=nxt.inspect()
                b["rows"][0]["receipt_sha"]=a["rows"][0]["receipt_sha"]
                with self.assertRaisesRegex(ValueError,"reserved receipt"):
                    nxt.db.close(nxt.pin,b)
            finally:
                nxt.db.db.close()

    def test_cli_reads_streams_and_writes_only_private_synthetic_book(self):
        c=self.fixture("worker",mixed=True)
        out=Path(c.path).parent/"private.book"
        inputs={"policy":c.policy,"inventory":dict(streams=c.streams(),invoices=c.invoices),"review":c.review}
        argv=["collect",str(c.path),c.pin,"policy",c.policy_pin,"inventory","review",c.review_pin,"--book",str(out)]
        def read(path):
            return inputs[path]
        with patch.object(T,"load",read),patch.object(sys,"argv",argv),patch.object(C.time,"time",return_value=c.now):
            with redirect_stdout(StringIO()) as stdout:
                self.assertEqual(C.main(),0)
            summary=json.loads(stdout.getvalue())
            self.assertEqual(summary["validated_rows"],127)
            self.assertNotIn(c.challenger,stdout.getvalue())
            self.assertEqual(out.stat().st_mode&0o777,0o600)
            self.assertEqual(json.loads(out.read_bytes()),c.inspect()[1])
            with redirect_stdout(StringIO()):
                self.assertEqual(C.main(),2)
        self.assertIsNone(c.db._read(c.pin)[2])

    def test_missing_and_late_disposition_indexes(self):
        c=self.fixture(mixed=True)
        s,_=c.inspect()
        self.assertEqual(sorted(x["reason"] for x in s["exceptions"]),
                         ["absent","failed","late","late","unacknowledged"])
        self.assertEqual(s["costs_unknown_for_absences"],1)
        self.assertFalse(s["all_slots_have_cost_observations"])
        for x in s["exceptions"]:
            r=c.records[x["index"]]
            if x["reason"]=="absent":
                self.assertEqual(r["kind"],"absent")
            elif x["reason"]=="failed":
                self.assertEqual(r["run"]["status"],"failed")
            elif x["reason"]=="unacknowledged":
                self.assertIsNone(r["ack"])
            else:
                due=next(z["due"] for z in c.plan["clusters"] if z["id"]==r["cluster"])
                self.assertGreater(r["ack"]["ack_at"],due)

    def test_saved_aggregates(self):
        self.assertEqual(results(),json.loads((C.HERE/"results.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
