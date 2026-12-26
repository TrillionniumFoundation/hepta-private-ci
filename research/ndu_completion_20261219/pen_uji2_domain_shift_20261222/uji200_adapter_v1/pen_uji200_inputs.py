"""Exact future data/parity admission; sensitive UJI files are opened only after output commit."""
from pathlib import Path
from hashlib import sha256
import json
import re
import byte_inputs as bio
import pen_anchor48_cases as anchor
import pen_uji200_score as score

DATA_ROOT=Path("/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1/data_run_v1")
PARITY_ROOT=Path("/home/qian-qi/.cache/ndu-pen-anchor48-qualification-282018167c22-v1/parity_run_v2")
ORIGINAL_ROOT=Path("/home/qian-qi/.cache/ndu-pen-anchor48-qualification-282018167c22-v1/qualification_v1")
PARITY_FREEZE=dict(bytes=1711,sha256="fa466ebe9f1c43613afab555902b33cfe56bc34c9e98bfad38ead82ad53569b0")
DATA_NAMES={"QUALIFICATION.json","INFERENCE.json","LABELS.json","DATA_RECEIPT.json",
    "PEN_INVENTORY.json","COLLISIONS.json","RUNTIME.json","RESULT.json"}
DATA_CAPS={"QUALIFICATION.json":65536,"INFERENCE.json":65536,"LABELS.json":8192,
    "DATA_RECEIPT.json":1048576,"PEN_INVENTORY.json":4194304,
    "COLLISIONS.json":16777216,"RUNTIME.json":2097152,"RESULT.json":2097152}
SENSITIVE=("LABELS.json","COLLISIONS.json","PEN_INVENTORY.json")
def need(ok,why):
    if not ok: raise ValueError(why)
def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def digest(s,n=64): return type(s) is str and len(s)==n and set(s)<=set("0123456789abcdef")
def exact_pin(p,cap):
    need(type(p) is dict and set(p)=={"bytes","sha256"} and type(p["bytes"]) is int
        and 0<=p["bytes"]<=cap and digest(p["sha256"]),"complete_bounded_future_pin")
def closed(h):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
        "terminal_confirmed","stdout_eof","stderr_eof","timed_out","cancelled"}
        and type(h["job_id"]) is str and h["job_id"] and digest(h["request_digest"])
        and type(h["exit_code"]) is int and h["exit_code"]==0
        and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof"))
        and h["timed_out"] is h["cancelled"] is False,"Root_accepted_prior_H0_full_close")
def prerequisite(auth,which,root,read):
    item=auth["prerequisites"][which]
    need(type(item) is dict and set(item)=={"publication","H","RESULT","MANIFEST"}
        and digest(item["publication"],40),"explicit_actual_prerequisite_no_null_or_default")
    closed(item["H"])
    for name,cap in (("RESULT",6*1024**2 if which=="parity" else 2*1024**2),("MANIFEST",65536)):
        exact_pin(item[name],cap)
    raw={n:read(str(root/(n+".json")),item[n],"prior_"+which+"_"+n)
         for n in ("RESULT","MANIFEST")}
    return item,raw,{k:anchor.parse(v) for k,v in raw.items()}

def admit(auth,bindings,read,deadline,state):
    need(not state and auth["data_results_review_complete"] is auth["parity_results_review_complete"] is True,
        "Root_full_actual_reviews_before_science")
    state.update(data=None,parity=None,sensitive_read_attempts=[],exp=None)
    da,draw,docs=prerequisite(auth,"data",DATA_ROOT,read);d,m=docs["RESULT"],docs["MANIFEST"]
    need(d["schema"]=="hepta.uji2.data-only-result.v1" and d["passed"] is d["completed"] is True
        and d["first_error"] is None and not d["cleanup_errors"]
        and d["runtime_unchanged"] is True and d["source_before"]==d["source_after"]
        and d["input_before"]==d["input_after"] and d["qualification"]["passed"] is True
        and len(d["qualification"]["cases"])==12 and d["preparation_work"]["complete"] is True
        and d["preparation_work"]["samples"]==11640 and d["preparation_work"]["selected_digits"]==400
        and d["PEN_work"]["complete"] is True and d["PEN_work"]["parsed_rows"]==10992
        and d["collision_work"]["samples"]==11640 and d["collision_work"]["selected_reused"]==400
        and d["collision_summary"]["PEN_unique_payloads_compared"]==10992
        and all(d[k]==0 for k in ("model_calls","HEADS_calls","risk_calls","fit_calls","exp_calls","child_Owner_calls"))
        and d["scientific_evaluation_authorized"] is False,"complete_data_only_prior_not_science_result")
    need(m["schema"]=="hepta.uji2.data-manifest.v1" and m["passed"] is True
        and m["scientific_evaluation_authorized"] is False and set(m["files"])==DATA_NAMES
        and m["files"]["RESULT.json"]==pin(draw["RESULT"])
        and set(d["outputs"])==DATA_NAMES-{"RESULT.json"} and all(
            row["complete"] is True and row["pin"]==m["files"][n] for n,row in d["outputs"].items()),
        "full_fixed_data_output_manifest")
    for n,p in m["files"].items():exact_pin(p,DATA_CAPS[n])
    safe={n:read(str(DATA_ROOT/n),m["files"][n],"data_before_"+n)
          for n in ("QUALIFICATION.json","INFERENCE.json","DATA_RECEIPT.json","RUNTIME.json")}
    inference=anchor.parse(safe["INFERENCE.json"]);receipt=anchor.parse(safe["DATA_RECEIPT.json"])
    need(receipt["schema"]=="hepta.uji2.pen-domain.v1" and receipt["profile"]==score.PROFILE
        and receipt["pairs"]==200 and receipt["digit_rows"]==400
        and receipt["source_member"]==dict(bytes=7125974,
            sha256="cc56f72f8477e763dd06a44746ba05a679e9232468aac93b3a7aad46a0300d61")
        and receipt["inference_sha256"]==pin(safe["INFERENCE.json"])["sha256"]
        and receipt["scoring_sha256"]==m["files"]["LABELS.json"]["sha256"]
        and receipt["new_model_calls"]==receipt["new_fit_calls"]==receipt["new_exp_calls"]==0
        and receipt["labels_in_inference"] is False and receipt["HEADS"] is receipt["RISK"] is None
        and type(inference) is list and len(inference)==len(receipt["identities"])==200,
        "fixed_converter_order_identity_without_labels")
    seen=set()
    for values,ids in zip(inference,receipt["identities"]):
        bio.check_time(deadline)
        need(type(values) is list and len(values)==2 and type(ids) is list and len(ids)==2
            and ids[0]["session"]==ids[1]["session"],"one_fixed_same_session_pair")
        for row,ident in zip(values,ids):
            need(type(row) is list and len(row)==16 and all(type(x) is int and 0<=x<=100 for x in row)
                and type(ident["ordinal"]) is int and 0<=ident["ordinal"]<11640
                and ident["ordinal"] not in seen and score.SESSION.fullmatch(ident["session"]) is not None
                and sha256(bytes(row)).hexdigest()==ident["payload_sha256"],"original_ordered_400_payloads")
            seen.add(ident["ordinal"])
    state["data"]=dict(accepted=True,actual=da,manifest=m["files"],receipt_pin=pin(safe["DATA_RECEIPT.json"]),
        inference_pin=pin(safe["INFERENCE.json"]),collision_summary=d["collision_summary"],
        sensitive_reads_before_outputs=0,selection_or_collision_filtering=False)
    pa,praw,pdocs=prerequisite(auth,"parity",PARITY_ROOT,read);p,pm=pdocs["RESULT"],pdocs["MANIFEST"]
    need(p["schema"]=="hepta.pen-anchor48.parity-result.v2" and p["passed"] is True
        and p["first_error"] is None and not p["cleanup_errors"] and not p["python_cleanup"]
        and p["source_before"]==p["source_after"] and p["inputs_before"]==p["inputs_after"]
        and p["parity_inputs_before"]==p["parity_inputs_after"]
        and p["compiler"]["before"]==p["compiler"]["after"] and p["workspace_before"]==p["workspace_after"]
        and p["new_compile_calls"]==p["old_test_replays"]==p["new_exact_cases"]==0
        and p["expected_new_commands"]==1 and p["original_H_exit_code"]==1
        and p["original_quality_passed"] is False and p["new_quality_gain"] is None
        and p["source_freeze"]==PARITY_FREEZE and p["parent_admission"]["accepted"] is True,
        "accepted_corrected_pair256_actual_not_old_failed_pair0")
    q=p["qualification"]
    need(q["complete"] is True and q["parity"]["complete"] is True
        and q["parity"]["reference_pin"]==anchor.REF_PIN and q["parity"]["HEADS_pin"]==anchor.HEAD_PIN
        and q["parity"]["comparison"]==dict(feature_words=48,new_left_F64_words=10,
            old_right_F32_words=10,classes=2) and len(p["commands"])==1,"all_corrected_reference_words")
    c=p["commands"][0];r=c["receipt"]
    need(c["name"]=="anchor48_parity" and c["complete"] is True
        and c["validation_error"] is c["owner_exception"] is None
        and r["passed"] is True and r["returncode"]==0 and r["first_error"] is r["cleanup_error"] is None
        and all(r[k] is True for k in ("started","wait_returned","waitpid_ECHILD","process_group_absent"))
        and r["eof"]==dict(stdout=True,stderr=True),"one_actual_closed_original_Owner")
    names={"anchor48_parity."+x for x in ("argv.json","stdin.bin","stdout.bin","stderr.bin","receipt.json")}
    checkpoints={"anchor48_parity/BASELINE.pending.json","anchor48_parity/BASELINE.json"}
    need(pm["schema"]=="hepta.pen-anchor48.parity-manifest.v2" and pm["mechanism_passed"] is True
        and pm["original_H_exit_code"]==1 and pm["original_quality_passed"] is False
        and pm["new_quality_gain"] is None and set(pm["files"])==names|checkpoints|{"RESULT.json"}
        and pm["files"]["RESULT.json"]==pin(praw["RESULT"]),"whole_corrected_parity_manifest")
    for n in sorted(names):
        raw=read(str(PARITY_ROOT/n),pm["files"][n],"parity_evidence")
        if n.endswith(".receipt.json"):
            need(anchor.parse(raw)==r and pin(raw)==c["receipt_pin"],"literal_persisted_original_receipt")
        if n.endswith(".stdin.bin"):
            request=anchor.parse(raw)
            need(request["parity"]["saved_reference_sha256"]==anchor.REF_PIN["sha256"]
                and request["parity"]["input_sha256"]==
                    "1b9e8923bb3109f2d5b10961a5cbc02149519450a513f84516e42eefed4a649c",
                "actual_pair256_raw_packet")
    cp=anchor.checkpoint_files(PARITY_ROOT,deadline)
    need(cp==p["checkpoint_files_after"] and {n:x["pin"] for n,x in cp.items()}==
        {n:pm["files"][n] for n in checkpoints},"prior_durable_checkpoint_identity")
    state["parity"]=dict(accepted=True,actual=pa,checkpoint_files=cp,
        original_H_exit_code=1,original_quality_passed=False,reference_pin=anchor.REF_PIN,
        input_metadata=p["inputs_before"],source_metadata=p["source_before"])
    materials={}
    for name in ("MODEL","HEADS","INFERENCE_ELF"):
        spec=bindings["fixed"][name]
        raw=read(spec["path"],spec["pin"],"fixed_"+name)
        materials[{"MODEL":"model","HEADS":"heads","INFERENCE_ELF":"binary_raw"}[name]]=raw
    need(pin(materials["model"])==anchor.MODEL_PIN and pin(materials["heads"])==anchor.HEAD_PIN,
         "original_model_trained_HEADS_no_replacement")
    materials["binary"]=bindings["fixed"]["INFERENCE_ELF"]
    exp={}
    for name in ("EXP_QUALITY","EXP_RESULT","EXP_MANIFEST","RECON_RESULT","RECON_MANIFEST"):
        spec=bindings["fixed"][name];exp[name]=read(spec["path"],spec["pin"],"saved_"+name)
    rm=anchor.parse(exp["RECON_MANIFEST"])
    need(rm["passed"] is True and rm["original_H_exit_code"]==1 and rm["original_quality_passed"] is False
        and rm["files"]["RESULT.json"]==pin(exp["RECON_RESULT"]),"accepted_reconciliation_manifest")
    lower,upper=score.saved_atoms(exp["EXP_QUALITY"],exp["EXP_RESULT"],exp["RECON_RESULT"],exp["EXP_MANIFEST"])
    state["exp"]=dict(pins={n:pin(v) for n,v in exp.items()},new_exp_calls=0,
        original_exp160_arguments=[[-5,2],[-5,1]],original_H_exit_code=1,original_quality_passed=False)
    return inference,receipt,materials,p,(lower,upper)

def read_sensitive(state,read):
    need(state.get("output_barrier_accepted") is True and state["sensitive_read_attempts"]==[],
         "labels_and_collision_inputs_after_complete_outputs_only")
    documents={}
    for name in SENSITIVE:
        state["sensitive_read_attempts"].append(name)
        raw=read(str(DATA_ROOT/name),state["data"]["manifest"][name],"after_outputs_"+name)
        documents[name]=anchor.parse(raw)
    c=documents["COLLISIONS.json"];inventory=documents["PEN_INVENTORY.json"]
    need(c["schema"]=="hepta.uji2.complete-collision-audit.v1" and c["complete"] is True
        and c["first_error"] is None and len(c["records"])==11640 and c["replacement_rows"]==0
        and c["candidate_selection_changed"] is False and c["match_uses_labels"] is False
        and c["summary"]==state["data"]["collision_summary"]
        and inventory["schema"]=="hepta.uji2.PEN-comparison-inventory.v1"
        and len(inventory["rows"])==10992 and inventory["all_rows_historically_model_exposed"] is True,
        "complete_collision_evidence_no_posthoc_filter")
    return documents["LABELS.json"]
