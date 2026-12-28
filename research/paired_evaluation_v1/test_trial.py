"""Synthetic receipts only. No model inference, network calls or archived score relabeling."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

import archive
from demo import sample, receipts, build
from trial import EXPOSED, Ledger, alpha, cutoff, evidence, digest, load


class Numeric(unittest.TestCase):
    def test_exact_cutoffs(self):
        self.assertEqual([cutoff(64,g,4) for g in (1,2,5,10)],[43,44,46,47])
        self.assertIsNone(cutoff(4,1,1))
        self.assertEqual(sum(k*alpha(g,k) for g,k in [(g,1+g%4) for g in range(1,301)]),
                         Fraction(1,20)*(1-Fraction(1,301)))

    def test_exhaustive_small_tails_and_inversion(self):
        for n in range(1,9):
            sequences=[sum(x) for x in product((0,1),repeat=n)]
            for w in range(n+1):
                q=alpha(1,2)
                tail,lower=evidence(n,w,q)
                self.assertEqual(Fraction(tail),Fraction(sum(i>=w for i in sequences),2**n))
                def exceed(bp):
                    p=Fraction(bp,10000)
                    return sum(p**i*(1-p)**(n-i) for i in sequences if i>=w)
                if w:
                    self.assertLessEqual(exceed(lower),q)
                self.assertGreater(exceed(lower+1),q)

    def test_archive_ineligible(self):
        x=archive.assess(load(archive.ROOT/"historical.json"))
        self.assertFalse(x["eligible"])
        self.assertEqual((x["rows"],x["lower_mse_than_persistence"]),(4,0))

    def test_json_duplicate(self):
        with TemporaryDirectory() as temp:
            f=Path(temp)/"plan"
            f.write_text('{"x":1,"x":2}')
            with self.assertRaises(ValueError):
                load(f)

    def test_toy_roundtrip(self):
        with TemporaryDirectory() as temp:
            toy=build(Path(temp)/"test.db")
        for field,value in toy.items():
            self.assertEqual(load(Path(__file__).parent/"toy"/(field+".json")),value)
        passing, blocked=toy["report"]["by_candidate"].values()
        self.assertTrue(passing["screen_pass"])
        self.assertEqual((blocked["wins"],blocked["returned"],blocked["timely"]),(6,11,9))
        self.assertEqual(blocked["missing"]+blocked["late_or_invalid"],12-blocked["timely"])


class Trial(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.db=Ledger(":memory:",lambda:self.now)
        self.p=sample(n=12,k=1)

    def tearDown(self):
        self.db.db.close()

    def start(self):
        self.mask=self.db.register(self.p)
        self.pin=self.mask["pin"]
        self.book=receipts(self.p,self.pin)
        self.slot=next(i for i,m in self.p["slots"].items() if m["role"]=="candidate")
        self.arm=[r for r in self.book["rows"] if r["slot"]==self.slot]
        self.now=1030

    def finish(self):
        result=self.db.close(self.pin,self.book)
        self.assertFalse(result["automatic_upgrade"])
        self.assertEqual(result,self.db.replay(self.pin))
        return result["by_candidate"][self.slot]

    def test_single_use_and_mask(self):
        self.start()
        public=json.dumps(self.mask)
        for model in self.p["slots"].values():
            self.assertNotIn(model["artifact_sha"],public)
            self.assertNotIn(model["role"],public)
        self.assertTrue(self.finish()["screen_pass"])
        with self.assertRaisesRegex(ValueError,"already closed"):
            self.db.close(self.pin,self.book)
        with self.assertRaises(ValueError):
            self.db.register(self.p)

    def test_clocks(self):
        self.now=1010
        with self.assertRaises(ValueError):
            self.db.register(self.p)
        self.now=1000
        self.start()
        self.now=1020
        for fn in [lambda:self.db.close(self.pin,self.book),lambda:self.db.replay(self.pin)]:
            with self.assertRaises(ValueError):
                fn()
        self.now=1021
        self.arm[0]["ack_at"]=1020
        self.assertEqual(self.finish()["wins"],12)

    def test_missing_baseline_affects_all_candidates(self):
        self.p=sample(k=2)
        self.start()
        self.book["rows"].pop(0)
        res=self.db.close(self.pin,self.book)
        for a in res["by_candidate"].values():
            self.assertEqual((a["wins"],a["missing"],a["timely"]),(11,1,11))
            self.assertTrue(a["count_threshold_met"])
            self.assertFalse(a["screen_pass"])
            self.assertIsNone(a["mean_net_gain"])

    def test_no_replies(self):
        self.start()
        self.book["rows"]=[]
        r=self.finish()
        self.assertEqual((r["missing"],r["wins"],r["null_tail"]),(12,0,"1"))

    def test_strict_best_plus_margin(self):
        self.start()
        self.arm[0]["quality"]=75
        self.arm[1]["quality"]=76
        r=self.finish()
        self.assertEqual((r["wins"],r["pairs"][0]["net_gain"]),(11,5))
        self.assertFalse(r["pairs"][0]["win"])
        self.assertTrue(r["pairs"][1]["win"])

    def test_baseline_can_change_by_cluster(self):
        self.start()
        self.book["rows"][0]["quality"]=95
        r=self.finish()
        self.assertEqual([x["net_gain"] for x in r["pairs"][:2]],[-5,20])

    def test_account_all_cost_components(self):
        self.start()
        self.arm[0]["costs"]["evaluation"]=7
        self.arm[1]["costs"]["transfer"]=8
        self.arm[2]["costs"]["inference"]=9
        self.arm[3]["costs"]["training"]=10
        r=self.finish()
        self.assertEqual([x["net_gain"] for x in r["pairs"][:4]],[8,6,4,2])
        self.assertEqual(r["reason_counts"]["cost"],3)
        self.assertIn("cost",r["blocked"])

    def test_total_cost(self):
        self.p["policy"]["total_budget"]=47
        self.start()
        r=self.finish()
        self.assertTrue(r["count_threshold_met"])
        self.assertEqual(r["blocked"],["total_cost"])

    def test_retention_floor(self):
        self.start()
        self.arm[0]["retention_bps"]=9500
        self.arm[1]["retention_bps"]=9499
        r=self.finish()
        self.assertEqual(r["wins"],11)
        self.assertIn("retention",r["blocked"])

    def test_mean_and_regression(self):
        self.start()
        self.arm[0]["quality"]=-100
        r=self.finish()
        self.assertTrue(r["count_threshold_met"])
        self.assertIn("mean_gain",r["blocked"])
        self.assertIn("severe_regression",r["blocked"])

    def test_late_failed_no_ack(self):
        self.start()
        self.arm[0]["ack_at"]=1021
        self.arm[1]["ack_at"]=None
        self.arm[2].update(status="failed",quality=None,retention_bps=None)
        r=self.finish()
        self.assertEqual((r["returned"],r["late_or_invalid"],r["wins"]),(12,3,9))

    def test_duplicate_or_inconsistent_receipts(self):
        self.start()
        for delta in (dict(slot="other"),dict(receipt_sha=self.arm[1]["receipt_sha"]),
                      dict(task_sha=digest("old")),dict(loaded_sha=digest("other")),
                      dict(started_at=1000),dict(ack_at=1040),dict(quality=True),dict(quality=5.0)):
            b=deepcopy(self.book)
            b["rows"][0].update(delta)
            with self.assertRaises(ValueError):
                self.db.close(self.pin,b)
        with self.assertRaises(ValueError):
            self.db.close(self.pin,dict(self.book,rows=self.book["rows"]+self.arm[:1]))
        self.assertEqual(self.finish()["wins"],12)

    def test_required_fields_and_control_roster(self):
        for field in ("best_expert","low_cost","parent","simple_merge","candidate"):
            p=deepcopy(self.p)
            p["slots"]={s:m for s,m in p["slots"].items() if m["role"]!=field}
            with self.assertRaises(ValueError):
                self.db.register(p)
        for key in ("source_sha","task_sha"):
            p=deepcopy(self.p)
            p["clusters"][0][key]=EXPOSED
            with self.assertRaisesRegex(ValueError,"exposed"):
                self.db.register(p)

    def test_version_and_registry_frozen(self):
        self.start()
        for key in ("evaluator_sha","metric_sha","environment_sha","pin"):
            with self.assertRaises(ValueError):
                self.db.close(self.pin,dict(self.book,**{key:digest("other")}))
        self.p["policy"]["margin"]=100
        self.assertEqual(self.finish()["wins"],12)
        with self.assertRaises(ValueError):
            self.db.replay(digest("not registered"))

    def test_consumed_even_if_missing(self):
        self.start()
        self.now=2000
        with self.assertRaises(ValueError):
            self.db.register(sample(g=2))
        self.book["rows"]=[]
        self.finish()
        for field in ("source_sha","task_sha","id"):
            p=sample(g=2)
            p["clusters"][1][field]=self.p["clusters"][0][field]
            with self.assertRaisesRegex(ValueError,"reserved"):
                self.db.register(p)
        for changes in [dict(horizon=8),dict(study=digest("other")[:16]),dict(generation=3)]:
            with self.assertRaises(ValueError):
                self.db.register(dict(sample(g=2),**changes))
        self.assertIn("pin",self.db.register(sample(g=2)))

    def test_prior_receipt_not_reusable(self):
        self.start()
        self.finish()
        self.now=2000
        p=sample(g=2)
        pin=self.db.register(p)["pin"]
        b=receipts(p,pin)
        self.now=2030
        b["rows"][-1]["receipt_sha"]=self.arm[0]["receipt_sha"]
        with self.assertRaisesRegex(ValueError,"reserved receipt"):
            self.db.close(pin,b)
        self.assertEqual(self.db.close(pin,receipts(p,pin))["alpha_per_candidate"],"1/240")


class Checks(unittest.TestCase):
    def test_correlated_packs_not_independent(self):
        db=Ledger(":memory:",lambda:1000)
        for key in ("source_sha","task_sha","id"):
            p=sample()
            p["clusters"][3][key]=p["clusters"][0][key]
            with self.assertRaisesRegex(ValueError,"repeated cluster"):
                db.register(p)
        db.db.close()

    def test_optional_control_must_be_beaten(self):
        db=Ledger(":memory:",lambda:1000)
        p=sample(k=1)
        token=digest("extra")[:16]
        p["slots"][token]=dict(role="persistence",artifact_sha=digest("continuation"))
        pin=db.register(p)["pin"]
        book=receipts(sample(k=1),pin)
        per=[r for r in book["rows"] if r["slot"]==next(iter(p["slots"]))]
        book["rows"] += [dict(r,slot=token,loaded_sha=p["slots"][token]["artifact_sha"],quality=90,
                             receipt_sha=digest(["persistence",r["cluster"]])) for r in per]
        db.clock=lambda:1030
        result=db.close(pin,book)
        self.assertEqual(next(iter(result["by_candidate"].values()))["wins"],0)
        db.db.close()

    def test_control_evidence_cannot_price_in_unlimited_resources(self):
        db=Ledger(":memory:",lambda:1000)
        p=sample(k=1)
        pin=db.register(p)["pin"]
        book=receipts(p,pin)
        book["rows"][0]["costs"]["transfer"]=20
        db.clock=lambda:1030
        result=db.close(pin,book)
        self.assertEqual(next(iter(result["by_candidate"].values()))["blocked"],["cost"])
        db.db.close()

    def test_inserted_pin_is_frozen(self):
        db=Ledger(":memory:",lambda:1000)
        p=sample()
        pin=db.register(p)["pin"]
        raw=db.db.execute("select frozen from trials where g=1").fetchone()[0]
        self.assertEqual(digest(json.loads(raw)),pin)
        self.assertEqual(json.loads(raw)["registered_at"],1000)
        db.db.close()

    def test_study_horizon_is_fixed(self):
        db=Ledger(":memory:",lambda:1000)
        p=dict(sample(),horizon=1)
        pin=db.register(p)["pin"]
        db.clock=lambda:1030
        db.close(pin,receipts(p,pin))
        db.clock=lambda:2000
        for horizon in (1,2):
            with self.assertRaises(ValueError):
                db.register(dict(sample(g=2),horizon=horizon))
        db.db.close()


if __name__=="__main__":
    unittest.main()
