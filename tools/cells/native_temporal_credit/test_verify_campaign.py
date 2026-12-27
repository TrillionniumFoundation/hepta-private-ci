"""Adversarial record-shape tests, using synthetic oracle records, not native evidence."""
from __future__ import annotations
import copy
import json
import statistics
import struct
import tempfile
import unittest
from pathlib import Path
import verify_campaign as audit
from cell_v9_oracle import Request, encode, evaluate, flatten_tasks

def synthetic_campaign(fixtures):
    train, heldout = flatten_tasks(fixtures["train"]), flatten_tasks(fixtures["heldout"])
    templates = {}
    for mode, name in audit.NAMES.items():
        weights, calls, history = [0,0], [], []
        for index in range(67):
            if index == 0:
                kind, callmode, eta, rows = "heldout_initial",0,0,heldout
            elif index <= 64:
                kind, callmode, eta, rows = "train",mode,16384,train
            elif index == 65:
                kind, callmode, eta, rows = "heldout_final",0,0,heldout
            else:
                kind, callmode, eta, rows = "train_final_diagnostic",0,0,train
            req=Request(callmode,eta,*weights,rows)
            output=evaluate(req)
            calls.append({"kind":kind,"mode":callmode,"eta":eta,"input_weights":weights[:],
                          "input_sha256":audit.sha(encode(req)),
                          "output_sha256":audit.sha(struct.pack("<14q",*output)),
                          "output_words":list(output),"cpu_ns":1000+index+mode,"wall_ns":2000+index+mode})
            if kind == "train":
                weights=list(output[11:13])
                history.append({"epoch":index,"loss_before_q16":output[8],
                                "gradient_q16":list(output[6:8]),"b_after_q16":weights[:]})
        templates[name]={"mode":mode,"final_b_q16":weights,"initial_heldout_loss_q16":calls[0]["output_words"][8],
                         "final_heldout_loss_q16":calls[65]["output_words"][8],
                         "final_train_loss_q16":calls[66]["output_words"][8],"history":history,"calls":calls,
                         "native_call_count":67,"training_rows":6144,
                         "training_cpu_ns":sum(c["cpu_ns"] for c in calls[1:65]),
                         "training_wall_ns":sum(c["wall_ns"] for c in calls[1:65])}
    summaries={}
    for name,arm in templates.items():
        summaries[name]={key:copy.deepcopy(arm[key]) for key in ("mode","final_b_q16","initial_heldout_loss_q16",
                         "final_heldout_loss_q16","final_train_loss_q16","training_rows")}
        for metric in ("training_cpu_ns","training_wall_ns"):
            values=[arm[metric]]*7
            summaries[name][metric]={"median":statistics.median(values),"min":min(values),"max":max(values),"samples":values}
    runs=[{"repetition":rep,"mode_order":[(rep+j)%5 for j in range(5)],"arms":copy.deepcopy(templates)} for rep in range(7)]
    return {"schema":"hepta.cell.native-temporal-credit.campaign.v1","repetitions":7,"native_call_count":2345,
            "fixture_sha256":audit.PINS["cell_v9_frozen_tasks.json"][0],"artifact_sha256":audit.PINS["temporal_credit_q16.so"][0],
            "driver_sha256":audit.PINS["run_campaign.py"][0],"runner_sha256":audit.PINS["native_runner.py"][0],
            "cost_scope":audit.COST_SCOPE,"learning_owner":audit.LEARNING_OWNER,"budget":audit.BUDGET,
            "started_at_utc":"2026-12-27T12:00:00+00:00","finished_at_utc":"2026-12-27T12:00:10+00:00",
            "host":{"system":"Linux","machine":"x86_64","python":"unit-test-records"},
            "runs":runs,"summaries":summaries,
            "campaign_cpu_ns":sum(c["cpu_ns"] for arm in templates.values() for c in arm["calls"])*7+10000,
            "campaign_wall_ns":sum(c["wall_ns"] for arm in templates.values() for c in arm["calls"])*7+20000}

class FrozenCampaignAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_path=Path(__file__).with_name("cell_v9_frozen_tasks.json")
        cls.fixtures=json.loads(cls.fixture_path.read_text())
        cls.report=synthetic_campaign(cls.fixtures)

    def reject(self,mutate,reason=None):
        report=copy.deepcopy(self.report)
        mutate(report)
        if reason:
            with self.assertRaisesRegex(AssertionError,reason): audit._verify_records(report,self.fixtures)
        else:
            with self.assertRaises((AssertionError,KeyError,ValueError)): audit._verify_records(report,self.fixtures)

    def test_complete_synthetic_records_pass_without_native_execution_claim(self):
        result=audit._verify_records(self.report,self.fixtures)
        self.assertEqual(result["native_calls_fully_checked"],2345)
        self.assertIn("not independent measurement",result["scope"])

    def test_empty_runs_cannot_pass(self):
        self.reject(lambda r:r.update(runs=[]),"seven runs")
        self.reject(lambda r:r.update(runs=[],native_call_count=0),"total call count")

    def test_self_declared_smaller_scope_cannot_pass(self):
        self.reject(lambda r:r.update(repetitions=6,native_call_count=2010,runs=r["runs"][:6]))

    def test_missing_round_rejected_even_with_full_reported_count(self):
        self.reject(lambda r:r["runs"].pop(),"seven runs")

    def test_duplicate_round_and_wrong_rotation(self):
        self.reject(lambda r:r["runs"][2].update(repetition=1),"repetition index")
        self.reject(lambda r:r["runs"][1].update(mode_order=[0,1,2,3,4]),"rotating mode")

    def test_missing_arm_and_changed_arm_identity(self):
        self.reject(lambda r:r["runs"][0]["arms"].pop("vector"),"arms mismatch")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"].update(mode=0),"mode")

    def test_skipped_training_and_relabelled_call(self):
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"].pop(1),"67 calls")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(kind="heldout_final"),"kind")

    def test_wrong_eta_and_call_mode_rejected_before_numeric_comparison(self):
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(eta=0),"eta")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(mode=0),"mode")

    def test_false_summary_and_history(self):
        self.reject(lambda r:r["summaries"]["vector"].update(final_heldout_loss_q16=123),"aggregate summary")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["history"][0].update(epoch=2),"history")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"].update(final_train_loss_q16=123),"final train summary")

    def test_cost_sums_and_aggregate_samples(self):
        self.reject(lambda r:r["runs"][0]["arms"]["vector"].update(training_cpu_ns=0),"CPU sum")
        self.reject(lambda r:r["summaries"]["vector"]["training_wall_ns"].update(median=0),"aggregate summary")
        self.reject(lambda r:r.update(campaign_wall_ns=0),"smaller than")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(cpu_ns=-1),"nonnegative")

    def test_wrong_numeric_output_hash_input_and_parameter_lineage(self):
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1]["output_words"].__setitem__(0,1),"output")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(input_sha256="0"*64),"input identity")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(output_sha256="0"*64),"output identity")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][2].update(input_weights=[0,0]),"weights")

    def test_false_pinned_identities_and_boolean_number(self):
        for field in ("artifact_sha256","fixture_sha256","runner_sha256","driver_sha256"):
            with self.subTest(field=field): self.reject(lambda r,f=field:r.update({f:"0"*64}),"identity")
        self.reject(lambda r:r["runs"][0]["arms"]["vector"]["calls"][1].update(mode=True),"type mismatch")

    def test_bad_timestamp_and_cost_claim_scope(self):
        self.reject(lambda r:r.update(finished_at_utc="2026-12-26T12:00:10+00:00"),"timestamp")
        self.reject(lambda r:r.update(budget="equal physical compute"),"budget scope")

    def test_public_entry_rejects_wrong_actual_artifact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact=Path(directory)/"fake.so"
            artifact.write_bytes(b"\x7fELF"+b"0"*100)
            with self.assertRaisesRegex(AssertionError,"actual source identity mismatch"):
                audit.verify(self.report,self.fixture_path,artifact)

if __name__=="__main__": unittest.main()
