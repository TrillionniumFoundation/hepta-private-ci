"""Verify saved records only: no torch, NumPy, Actor, optimizer or broker imports."""
from pathlib import Path
from decimal import Decimal
from bisect import bisect_right
from collections import Counter
from datetime import datetime, timezone
import hashlib, json, math
ROOT=Path(__file__).resolve().parent
CURRENT="c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286"
def canonical(x): return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(x): return hashlib.sha256(canonical(x)).hexdigest()
def utc(x): return datetime.fromtimestamp(x/1000,timezone.utc).isoformat()
def main():
    transfer=json.loads((ROOT/"AUDIT_LEDGER.private.json").read_bytes()); files=transfer["files"]
    for path,f in files.items():
        b=f["text"].encode()
        assert path==f["path"] and len(b)==f["size"] and hashlib.sha256(b).hexdigest()==f["sha256"],path
    base=transfer["device_root"]; jobs=transfer["selected_job_ids"][:2]
    def obj(path): return json.loads(files[path]["text"])
    cp=base+"/candidates/"+CURRENT+"/artifact/candidate.json"; current=obj(cp)
    jp=base+"/control/jobs/"+CURRENT+".json"; job=obj(jp)
    pp=job["parent_directory"]+"/candidate.json"; parent=obj(pp)
    bp=job["base_directory"]+"/base-manifest.json"; bm=obj(bp)
    assert current["parent_id"]==parent["candidate_id"]==job["parent_id"]
    assert files[pp]["sha256"]==current["training_lineage"]["parent_manifest_sha256"]==job["parent_manifest_sha256"]
    assert current["base_id"]==parent["base_id"]==digest(bm)
    assert current["base_revision"]==bm["revision"]
    assert current["training_lineage"]["completed_jobs_are_cumulative_updates"] is False
    train=current["final_price_raw_forward_receipts"]; tids=[x["training_row_id"] for x in train]
    assert len(train)==len(set(tids))==32
    for key in ("applied_row_ids","measurement_row_ids","gradient_attempted_row_ids","reserved_row_ids"):
        assert set(current["row_accounting"][key])==set(tids),key
    assert set(job["training_row_ids"])==set(tids)
    parent_train=current["parent_price_forward_receipts"]
    assert set(x["training_row_id"] for x in parent_train)==set(tids)
    input_train={x["price_input_id"] for x in train}; parent_input_train={x["price_input_id"] for x in parent_train}
    assert len(input_train)==len(parent_input_train)==32
    train_index=[{k:r[k] for k in ("training_row_id","price_input_id","anchor_ms","outcome_available_at_ms","target_class","price_input_profile")} for r in train]
    all_rows=[]; summaries=[]
    for jid in jobs:
        folder=base+"/evaluation/"+jid; plan=obj(folder+"/plan.json"); qual=obj(folder+"/qualification.json")
        outcomes=[obj(folder+f"/outcome-{s:03}.json") for s in range(101)]; counts=Counter(o["status"] for o in outcomes); rows=[]
        assert counts["OBSERVED"]==qual["observed"] and counts["CENSORED"]==qual["censored"]
        for out in outcomes:
            if out["status"]!="OBSERVED": continue
            s=out["slot"]; ppath=folder+f"/prediction-{s:03}.json"; ipath=folder+f"/input-{s:03}.json"; opath=folder+f"/outcome-{s:03}.json"
            pred=obj(ppath); inp=obj(ipath)
            assert files[ppath]["sha256"]==out["prediction_file_sha256"]
            assert files[ipath]["sha256"]==pred["input_receipt_sha256"]
            assert all(v["candidate_id"]==plan["candidate_id"] and v["plan_id"]==plan["plan_id"] and v["slot"]==s for v in (pred,inp,out))
            assert pred["parent_id"]==parent["candidate_id"]
            assert pred["trained_until_ms"]==out["trained_until_ms"]<pred["anchor_ms"]
            state=pred["input"]; sample=inp["sample"]; snap=sample["input_snapshot"]; anchor=pred["anchor_ms"]; quotes=snap["quotes"]
            assert inp["state"]==state and digest(state)==pred["input_id"]==inp["input_id"]
            for k in ("candidate_price_input_id","parent_price_input_id","action_input_id"):
                assert pred[k]==inp[k]==pred["input_id"]
            assert digest(snap)==sample["sample_id"]==pred["sample_id"]
            assert sample["targets"]==[None,None] and sample["outcome_receipts"]==[None,None]
            assert 6<=len(quotes)<=24 and quotes[-1]["t"]==anchor
            assert all(a["t"]<b["t"] for a,b in zip(quotes,quotes[1:]))
            assert all(q["t"]<=anchor and 0<float(q["bid"])<=float(q["ask"]) for q in quotes)
            assert all(q["known_at_ms"]<=sample["known_at_ms"]<=inp["committed_at_ms"] for q in quotes)
            midpoint=(Decimal(str(quotes[-1]["bid"]))+Decimal(str(quotes[-1]["ask"])))/2
            rebuilt={"instrument":state["instrument"],"anchor_ms":anchor,"reference_mid":str(midpoint),"horizon_sec":300,"columns":["offset_ms","bid","ask"],"quotes":[[q["t"]-anchor,str(q["bid"]),str(q["ask"])] for q in quotes],"quantity":"underlying MID return; not execution profit"}
            assert rebuilt==state
            assert anchor<=inp["committed_at_ms"]<=pred["created_at_ms"]<=out["prediction_available_ms"]<out["outcome_ms"]<=out["evaluated_at_ms"]
            assert anchor+300000<=out["outcome_ms"]<=anchor+305000
            assert pred["horizon_sec"]==out["horizon_sec"]==300
            assert math.isfinite(out["return_bps"]) and out["target_class"]==bisect_right((-10.,-3.,-1.,1.,3.,10.),out["return_bps"])
            for k in ("candidate_probs","candidate_raw_probs","parent_probs","calibrated_parent_probs"):
                assert len(pred[k])==7 and all(math.isfinite(x) for x in pred[k])
            row={"job_id":jid,"plan_id":plan["plan_id"],"slot":s,"sample_id":pred["sample_id"],"input_id":pred["input_id"],"anchor_ms":anchor,"anchor_utc":utc(anchor),"horizon_sec":300,"committed_at_ms":inp["committed_at_ms"],"prediction_available_ms":out["prediction_available_ms"],"outcome_ms":out["outcome_ms"],"target_class":out["target_class"],"quote_count":len(quotes),"input_file_sha256":files[ipath]["sha256"],"prediction_file_sha256":files[ppath]["sha256"],"outcome_file_sha256":files[opath]["sha256"],"outcome_quote_receipt":out["outcome_receipt"],"source_prefix_count":len(out["source_prefixes"]),"current_price_input_overlap":pred["input_id"] in input_train,"current_parent_price_input_overlap":pred["input_id"] in parent_input_train}
            rows.append(row); all_rows.append(row)
        summaries.append({"job_id":jid,"plan_id":plan["plan_id"],"candidate_id":plan["candidate_id"],"plan_sha256":files[folder+"/plan.json"]["sha256"],"qualification_sha256":files[folder+"/qualification.json"]["sha256"],"actual_outcome_files":101,"observed":counts["OBSERVED"],"censored":counts["CENSORED"],"first_observed_anchor_utc":utc(min(r["anchor_ms"] for r in rows)),"last_observed_outcome_utc":utc(max(r["outcome_ms"] for r in rows)),"historical_status":qual.get("status",qual.get("decision")),"historical_promotion_performed":qual.get("promotion_performed")})
    assert len(all_rows)==62
    unique={k:len({r[k] for r in all_rows}) for k in ("sample_id","input_id","anchor_ms","outcome_quote_receipt")}
    assert unique["sample_id"]==unique["input_id"]==unique["anchor_ms"]==62
    last_hist=max(r["outcome_ms"] for r in all_rows); first_train=min(r["anchor_ms"] for r in train)
    assert last_hist<first_train and not any(r["current_price_input_overlap"] or r["current_parent_price_input_overlap"] for r in all_rows)
    action=current["action_phase"]["unique_row_ids"]; action_cutoff=current["action_training_profile"]["train_cutoff_ms"]
    assert len(action)==len(set(action))==40 and action_cutoff<min(r["anchor_ms"] for r in all_rows)
    parent_cutoff=parent["window"]["training_end_ms"]; assert parent_cutoff<min(r["anchor_ms"] for r in all_rows)
    result={"schema":"hepta.pocket4.historical-input-membership-audit.v1","status":"PASS_RECORD_IDENTITY_CAUSAL_RECONSTRUCTION_AND_CURRENT_PRICE_DISJOINTNESS","audited_file_count":len(files),"historical_jobs":summaries,"observed_rows":62,"unique_counts":unique,"all_62_prediction_and_input_hash_links_verified":True,"causal_inputs_reconstructed":62,"timeline_checks":62,"current_price_training_members":32,"current_price_input_intersection_count":0,"current_parent_calibration_input_intersection_count":0,"current_price_first_anchor_utc":utc(first_train),"latest_historical_outcome_utc":utc(last_hist),"gap_before_current_price_first_anchor_ms":first_train-last_hist,"current_act_members":40,"current_act_cutoff_utc":utc(action_cutoff),"current_act_temporal_nonoverlap_under_recorded_cutoff":True,"current_act_raw_source_rows_reconstructed":False,"parent_id":parent["candidate_id"],"parent_manifest_sha256":files[pp]["sha256"],"parent_parent_id":parent["parent_id"],"parent_record_created_utc":utc(parent["created_at_ms"]),"parent_training_cutoff_utc":utc(parent_cutoff),"parent_ancestor_raw_training_members_reconstructed":False,"base_repository":bm["repository"],"base_revision":bm["revision"],"base_model_sha256":bm["files"]["model.safetensors"]["sha256"],"base_tokenizer_sha256":bm["files"]["tokenizer/tokenizer.json"]["sha256"],"current_job_sha256":files[jp]["sha256"],"historical_selection_exposure":{"both_have_previous_qualifications":True,"previous_probes_may_not_be_reused_for_promotion":job["previous_probes_may_not_be_reused_for_promotion"],"policy":job["completed_history_policy"],"fresh_unseen_holdout_claimed":False,"permitted_scope":"RETROSPECTIVE_REPLAY_CANDIDATE_NOT_PROSPECTIVE_EFFICACY"},"source_prefix_bytes_rehashed":False,"transformer_hidden_256_or_scorer_features_saved_in_these_records":False,"no_hidden_claim_note":"Committed native_episode contains derived feature rows, not transformer/scorer/ACT hidden activations. ACT 2-logit caches are not hidden inputs.","model_forwards":0,"model_edits":0,"optimizer_or_solver_calls":0,"orders":0}
    out=ROOT/"public"; out.mkdir(exist_ok=True)
    for name,data in (("RESULT.json",result),("OBSERVED_SAMPLE_INDEX.json",all_rows),("CURRENT_PRICE_TRAINING_INDEX.json",train_index),("CURRENT_ACT_TRAINING_IDS.json",action)):
        (out/name).write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__": main()

