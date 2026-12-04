"""Controller/evidence tests; synthetic records are never model efficacy results."""
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"code"))
import campaign_order
import report
import run

def manifest(rows):
    jobs=[]
    for j,row in enumerate(rows):
        for arm in ("base","candidate"):
            jobs.append({"arm":arm,"pair_index":j,"samples":[{"row":j,"replicate":0}]})
    return {"identity":"fixture-controller-only","rows":rows,"jobs":jobs}

def record(out,m,i,arm,correct=False,attempt=0,outcome="complete",error=None,tokens=10):
    row=m["rows"][i];base=out/"samples"/report.key(row["id"],0,arm)/f"attempt-{attempt:03d}";base.mkdir(parents=True)
    request={"manifest_identity":m["identity"]};(base/"request.json").write_text(json.dumps(request))
    rec={"manifest_identity":m["identity"],"item_id":row["id"],"replicate":0,"arm":arm,
         "outcome":outcome,"finish_reason":"length","generation_tokens":tokens,"wall_seconds":1.,
         "raw_files":{},"grade":{"correct":correct,"grader_error":error}}
    (base/"terminal.json").write_text(json.dumps(rec));return base

class CampaignTests(unittest.TestCase):
    def test_model_asset_bytes_inventory_and_download_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for arm in ("base","candidate"):
                d=root/"models"/arm;d.mkdir(parents=True)
                (d/"config.json").write_text('{"model_type":"fixture"}')
                (d/"tokenizer_config.json").write_text('{"chat_template":"fixed"}')
                (d/"weights.safetensors").write_text("weights have a separate complete-file hash")
                (d/".cache").mkdir();(d/".cache/download.lock").write_text("cache")
            with patch.object(run,"ROOT",root):
                aux=run.model_auxiliary_identity()
                self.assertEqual(len(aux),4)
                m={"model_auxiliary_sha256":aux,"source_sha256":aux}
                m["identity"]=run.hashlib.sha256(run.canonical(m)).hexdigest()
                run.verify_manifest(m)
                (root/"models/base/.cache/download.lock").write_text("different cache")
                run.verify_manifest(m)
                new=root/"models/base/generation_config.json";new.write_text("{}")
                with self.assertRaises(ValueError):run.verify_manifest(m)
                new.unlink()
                (root/"models/candidate/tokenizer_config.json").write_text("drift")
                with self.assertRaises(ValueError):run.verify_manifest(m)

    def test_manifest_plan_runs_only_after_writer_lock(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"new-output"
            args=SimpleNamespace(output=out,freeze_only=True)
            def protected_plan(given):
                self.assertTrue((out/"writer.lock").exists())
                with (out/"writer.lock").open("a") as other:
                    with self.assertRaises(BlockingIOError):
                        run.fcntl.flock(other,run.fcntl.LOCK_EX|run.fcntl.LOCK_NB)
                return {"identity":"fixture-lock-only"}
            import contextlib,io
            with patch.object(run,"plan",side_effect=protected_plan),contextlib.redirect_stdout(io.StringIO()):
                run.orchestrate(args)
            self.assertFalse((out/"budget.json").exists())

    def test_formal_replicate_budget_and_guard_drift_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"evidence").mkdir()
            (root/"evidence/rebuild_manifest.json").write_text("{}")
            (root/"evidence/adapter_checks.json").write_text(json.dumps({"grade_admitted":True,"source_sha256":{}}))
            data=root/"input.jsonl";data.write_text('{"id":"fixture"}\n')
            for hours,guard,reps in ((23,2400,4),(24,2399,4),(24,2400,1)):
                args=SimpleNamespace(kind="formal",max_tokens=32768,data=data,output=root/"out",
                                     block_size=1,max_hours=hours,pair_guard_seconds=guard,replicates=reps,schedule="2math1ifeval")
                with patch.object(run,"ROOT",root),self.assertRaisesRegex(ValueError,"exactly 24 hours"):
                    run.plan(args)

    def test_full_coverage_and_unchanged_rows(self):
        rows=[{"id":f"m{i}","kind":"math"} for i in range(500)]+[{"id":f"i{i}","kind":"ifeval"} for i in range(541)]
        before=json.dumps(rows,sort_keys=True)
        pairs=list(campaign_order.ordered_pairs(rows,4,"2math1ifeval"))
        self.assertEqual(len(pairs),2541);self.assertEqual(len(set(pairs)),2541)
        self.assertEqual([rows[i]["kind"] for i,r in pairs[:6]],["math","math","ifeval"]*2)
        self.assertEqual(sum(r==0 for i,r in pairs),1041)
        self.assertTrue(all(r==0 for i,r in pairs[:1041]))
        self.assertTrue(all(rows[i]["kind"]=="math" for i,r in pairs[1041:]))
        self.assertEqual(json.dumps(rows,sort_keys=True),before)

    def test_missing_arm_cap_and_failed_attempt_cost(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td);m=manifest([{"id":"m0","kind":"math"},{"id":"m1","kind":"math"}])
            (out/"manifest.json").write_text(json.dumps(m))
            record(out,m,0,"base",False)
            record(out,m,0,"candidate",True,attempt=0,outcome="failed",tokens=5)
            record(out,m,0,"candidate",True,attempt=1,tokens=7)
            record(out,m,1,"base",True)
            r=report.summarize(out);p=r["panels"]["math"]
            self.assertEqual(p["graded_pairs"],1);self.assertEqual(p["paired_accuracy"],{"base":0.,"candidate":1.})
            self.assertEqual(len(p["incomplete_pairs"]),1)
            self.assertEqual(r["durable_generated_token_lower_bound_all_attempts"],32)
            self.assertEqual(r["attempt_count"],4)
            self.assertEqual(p["question_cluster_paired_difference"]["ci95"],[-1.,1.])
            self.assertEqual(p["cap_count_completed_by_arm"],{"base":2,"candidate":1})

    def test_grader_error_is_missing_not_a_false_answer(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td);m=manifest([{"id":"m0","kind":"math"}]);(out/"manifest.json").write_text(json.dumps(m))
            record(out,m,0,"base",False,error="timeout")
            record(out,m,0,"candidate",True)
            p=report.summarize(out)["panels"]["math"]
            self.assertEqual(p["completed_pairs"],1);self.assertEqual(p["graded_pairs"],0)
            self.assertEqual(len(p["grader_unavailable_pairs"]),1)

    def test_raw_tamper_not_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td);m=manifest([{"id":"m0","kind":"math"}]);(out/"manifest.json").write_text(json.dumps(m))
            base=record(out,m,0,"base")
            p=base/"terminal.json";v=json.loads(p.read_text());v["raw_files"]={"response.txt":"0"*64}
            p.write_text(json.dumps(v));(base/"response.txt").write_text("tampered")
            r=report.summarize(out);self.assertEqual(len(r["integrity_errors"]),1)
            self.assertEqual(r["complete_samples"],0)
            with self.assertRaises(ValueError):run.previous_complete(base.parent,m["identity"])

    def test_pair_budget_finishes_second_arm_and_does_not_reset(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td);m=manifest([{"id":"m0","kind":"math"},{"id":"m1","kind":"math"}])
            (out/"manifest.json").write_text(json.dumps(m))
            args=SimpleNamespace(output=out,data=Path("fixture.jsonl"),max_hours=1.,pair_guard_seconds=2400)
            clock=[10000.];calls=[]
            def fake_worker(cmd,check,timeout):
                j=int(cmd[-1]);calls.append(j)
                record(out,m,j//2,m["jobs"][j]["arm"],correct=True)
                clock[0]+=2500 if j==0 else 600
                return SimpleNamespace(returncode=0)
            with patch.object(run,"plan",return_value=m),patch.object(run.time,"time",side_effect=lambda:clock[0]),patch.object(run.subprocess,"run",side_effect=fake_worker):
                run.orchestrate(args)
                self.assertEqual(calls,[0,1])
                self.assertEqual(json.loads((out/"terminal.json").read_text())["stop_reason"],"pair_admission_guard")
                original=json.loads((out/"budget.json").read_text())
                clock[0]+=20;run.orchestrate(args)
                self.assertEqual(calls,[0,1]);self.assertEqual(json.loads((out/"budget.json").read_text()),original)
                args.max_hours=2.
                with self.assertRaises(ValueError):run.orchestrate(args)

    def test_deadline_keeps_incomplete_pair(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td);m=manifest([{"id":"m0","kind":"math"}]);(out/"manifest.json").write_text(json.dumps(m))
            args=SimpleNamespace(output=out,data=Path("fixture.jsonl"),max_hours=1.,pair_guard_seconds=2400)
            clock=[10000.];calls=[]
            def fake_worker(cmd,check,timeout):
                j=int(cmd[-1]);calls.append(j);record(out,m,0,"base",correct=True);clock[0]+=3601
                return SimpleNamespace(returncode=0)
            with patch.object(run,"plan",return_value=m),patch.object(run.time,"time",side_effect=lambda:clock[0]),patch.object(run.subprocess,"run",side_effect=fake_worker):
                run.orchestrate(args)
            r=json.loads((out/"terminal.json").read_text())
            self.assertEqual(calls,[0]);self.assertEqual(r["stop_reason"],"hard_deadline")
            self.assertEqual(r["panels"]["math"]["graded_pairs"],0)
            self.assertEqual(len(r["panels"]["math"]["incomplete_pairs"]),1)

if __name__=="__main__":unittest.main()

