"""Complete immutable capture/data admission; no model or DP execution."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
from common import need,parse,canonical,identity
from terminal_substitution import exact,evaluate_T6_root
from cb_audit import WORLDS,TOTAL
LAWS=("learned","independent")
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()

def checked_baseline(private_values,private_risk,public_report,actions,n):
    base=list(map(exact,private_values["values"]["normalized"]["A"]))
    d=list(map(exact,private_values["occupancy"]["A"]))
    metrics=private_risk["all_state_metrics"]["A"]
    need(len(base)==len(d)==len(metrics)==n and private_values["actions"]["A"]==actions,
         "retained A policy/value/risk extent")
    need(all(0<=v<=1 for v in d) and d[0]==1,"retained A DAG occupancy domain")
    old=public_report["arms"]["A"]
    need(str(base[0])==old["normalized_value"]["root_exact"] and
         digest(list(map(str,base)))==old["normalized_value"]["exact_vector_sha256"] and
         digest(list(map(str,d)))==old["occupancy"]["candidate_occupancy_sha256"],
         "public/private A values and occupancy identity")
    risk_report=public_report["secondary_risk"]["arms"]["A"]
    need(digest(metrics)==risk_report["all_state_metrics_sha256"] and
         metrics[0]==risk_report["root"],"public/private A risk identity")
    return base,d,metrics,old

def admit_capture(reader,pins,here,binding):
    manifest=reader.take("original_manifest")
    need(manifest["schema"]=="new32-original-evidence-archive-v1","original archive schema")
    for role,member in pins["original_manifest_members"].items():
        need(manifest["files"][member]==pins["roles"][role],"original member identity link")
    hm=reader.take("capture_manifest");hr=reader.take("capture_results")
    need(hm["files"]["RESULTS.json"]==pins["roles"]["capture_results"]
         and hr["schema"]=="observable-fixed-witness-hidden-capture-v1"
         and hr["status"]=="BASELINE_WORD_GATE_PASS_FEATURE_CACHE_READY_NO_CANDIDATE"
         and hr["counts"]["hidden_rows_copied"]==TOTAL
         and hr["counts"]["actual_word_gated_rows"]==TOTAL
         and hr["counts"]["hidden_words_written"]==TOTAL*49,"complete original H49 capture")
    hrows={z["world"]:z for z in hr["worlds"]}
    need(len(hrows)==32 and set(hrows)==set(WORLDS),"complete H49 world list")
    cm=reader.take("CB85/MANIFEST");cr=reader.take("CB85/RESULTS")
    cc=reader.take("CB85/COMPLETE");co=reader.take("CB85/OWNER_RESULT")
    cs=reader.take("CB85/SOURCE_SEAL");cq=reader.take("CB85/REQUEST")
    status=parse((here/"CAPTURE_H_STATUS.json").read_bytes())
    need(status["job_id"]==pins["capture_source"]["H_job"] and status["state"]=="succeeded"
         and status["exit_code"]==0 and status["output_complete"] and status["output_durable"]
         and status["terminal_publication_confirmed"] and not status["timed_out"]
         and not status["cancelled"] and not status["automatic_retry"],
         "root-published durable terminal capture metadata")
    need(co["status"]=="CHILD_SUCCEEDED" and co["exit_code"]==0 and co["reaped"]
         and co["child_started"] and co["error"] is None and not co["new_key_retry"]
         and co["request"]==pins["roles"]["CB85/REQUEST"],"original capture owner reaped")
    need(cc["results"]==pins["roles"]["CB85/RESULTS"]
         and cc["manifest"]==pins["roles"]["CB85/MANIFEST"]
         and cm["files"]["RESULTS.json"]==cc["results"]
         and cc["status"]==cr["status"]=="PASS_ORIGINAL_A_X85_CAPTURE_AND_RECORDED_OUTPUT_WORD_GATES",
         "complete original CB85 capture receipt chain")
    need(cr["request"]==pins["roles"]["CB85/REQUEST"] and
         cr["source_seal"]==cq["source_seal"]==pins["roles"]["CB85/SOURCE_SEAL"]
         and cq["stage"]=="CAPTURE_A_ONLY" and len(cs["files"])==18,
         "bound original source and one-parent request")
    need(cr["all_bound_existing_local_H49_words_matched"] and cr["parent_preserved"]
         and cr["zero_tolerance_gates"] and cr["capture_bytes"]==TOTAL*85*8,
         "capture full-word and parent gates")
    c=cr["counts"]
    for k,n in (("actual_predict_returned",TOTAL),("original_represent_returned",TOTAL),
                ("H49_words_compared",TOTAL*49),("captured_x85_rows",TOTAL),
                ("captured_x85_words",TOTAL*85),("captured_x85_bytes",TOTAL*85*8)):
        need(c[k]==n,"exact original capture count "+k)
    for k in ("branch_evaluations","candidate_checkpoints","gradient_updates","training_steps",
              "new_occupancy_calls","new_risk_DP_calls","new_value_DP_calls",
              "parameter_edits","new_worlds","new_seeds","separate_hidden_forward_calls"):
        need(c[k]==0,"capture performed no candidate work "+k)
    for role,member in pins["capture_manifest_members"].items():
        need(cm["files"][member]==pins["roles"][role],"actual captured member link")
    before=reader.take("CB85/NUMERIC_PROFILE_BEFORE")
    after=reader.take("CB85/NUMERIC_PROFILE_AFTER")
    tap=reader.take("CB85/ACTOR_TAP_ADMISSION")
    index=reader.take("CB85/CAPTURE_INDEX")
    need(before==after==binding["numeric_profile"]["numerical_contract"],
         "same before/after original captured numerical contract")
    need(tap==hr["tap"] and tap["exact_inverse_AST_identity"],"unchanged original capture tap")
    need(index["schema"]=="original-A-CB85-word-capture-v1" and index["rows"]==TOTAL
         and index["dimensions"]==85 and index["word_bytes"]==8
         and index["parent_canonical"]==pins["parent_canonical"]
         and index["numeric_profile"]==after and not index["projection_executed"]
         and not index["branch_executed"] and index["all_existing_local_H49_words_matched"],
         "actual immutable original-input index")
    need(cr["worlds"]==index["worlds"] and [w["world"] for w in cr["worlds"]]==list(WORLDS),
         "same actual captured world and row order")
    xrows={x["world"]:x for x in cr["worlds"]}
    for world in WORLDS:
        x=xrows[world];h=hrows[world]
        need(hm["files"]["private/"+world+".H49.f64"]==pins["roles"][world+"/H49"]==h["H"]
             and x["matched_existing_H49"]==h["H"] and x["all_existing_H49_words_match"]
             and x["capture"]==pins["roles"][world+"/X85"]
             and x["inputs"]==pins["roles"][world+"/INPUTS"]
             and x["forward"]==pins["roles"][world+"/FORWARD"]
             and x["summary"]==pins["roles"][world+"/SUMMARY"],
             "one captured X/H and original world binding")
    return hrows,xrows,{"status":"COMPLETE_ORIGINAL_CAPTURE_AND_DATA_ADMISSION",
      "capture_job":status["job_id"],"capture_results":pins["roles"]["CB85/RESULTS"],
      "input_roles":pins["summary"],"new_full_Actor_calls":0,"new_represent_calls":0}

def prepare_law(reader,w,law,x,old,summary,cost,check):
    check()
    values=reader.take(w+"/"+law+"/VALUES");risk=reader.take(w+"/"+law+"/RISK")
    n=len(x["states"]);actions=old["actions"]["A"]
    base,d,metrics,report=checked_baseline(values,risk,summary["laws"][law],actions,n)
    dist=risk["root_distributions"]["A"]
    need(digest(dist)==metrics[0]["absolute_terminal_distribution_sha256"],
         "retained original A root-CDF digest")
    source=x["raw"][law]
    posterior=source["posterior"];rewards=source["terminal_rewards"]
    need(len(posterior)==len(rewards)==n,"complete original posterior and stored rewards")
    fee=report["occupancy"]["expected_stored_fee_exact"]
    eta=report["occupancy"]["expected_fee_roundoff_eta_exact"]
    data={"occupancy":list(map(str,d)),"posteriors":posterior,"rewards":rewards,
          "baseline_root":str(base[0]),"baseline_fee":fee,"baseline_eta":eta,
          "baseline_distribution":dist}
    cost["baseline_root_reconstructions_started"]+=1
    result=evaluate_T6_root(x["states"],x["masks"],data["occupancy"],posterior,rewards,
         actions,actions,data["baseline_root"],fee,eta,dist)
    need(result["delta_primary_exact"]=="0" and all(F(v)==0 for v in result["risk_delta"].values())
         and result["A_risk"]==metrics[0]["absolute_terminal_charge"],
         "independent exact A root-law and original risk metric reconstruction")
    need(result["expected_terminal_charge_exact"]==
         report["occupancy"]["expected_terminal_charges_exact"]
         and result["A_reward_roundoff_exact"]==
         metrics[0]["expected_terminal_reward_roundoff_correction_exact"],
         "original terminal charge and posterior reward-roundoff identities")
    cost["baseline_root_reconstructions_completed"]+=1
    check();return data,result
