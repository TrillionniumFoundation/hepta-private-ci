"""Fixed 200 anchor48 invocations; original Owner, no labels and no policy selection."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import json
import os
import byte_inputs as bio
import worker_checks as checks
import pen_prepare
import pen_anchor48_cases as anchor
from pen_constrained_backoff import score_word

N=200
STDOUT_CAP=262144
STDERR_CAP=65536
CHECKPOINT_CAPS=dict(opens=3,read_calls=64,read_bytes=65538,read_requested_bytes=2097216,
    write_calls=32,write_bytes=32768,write_requested_bytes=1048576,seek_calls=2,fsync_calls=3,
    link_calls=1,metadata_calls=14,canonicalize_calls=4,hash_calls=3,hash_bytes=98304,time_checks=98)
LOAD_CAPS=dict(artifact_hash_calls=1,artifact_hash_bytes=14168,f64_decodes=1758,
    finite_checks=1758,scale_checks=144,fit_json_bytes=0,fit_target_word_comparisons=0)

def need(ok,why):
    if not ok: raise ValueError(why)
def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def uint(x,cap=(1<<64)-1): return type(x) is int and 0<=x<=cap
def vector(x,n): return type(x) is list and len(x)==n and all(uint(v) for v in x)
def bounded_fields(row,caps):
    need(all(k in row and uint(row[k],v) for k,v in caps.items()),"complete_bounded_work_fields")
def f32_value(word):
    need(uint(word,(1<<32)-1),"one_F32_word")
    e=(word>>23)&255; mant=word&((1<<23)-1)
    need(e!=255,"finite_original_F32_output")
    if e: mant|=1<<23
    power=e-150 if e else -149
    value=Fraction(mant<<power) if power>=0 else Fraction(mant,1<<(-power))
    return -value if word>>31 else value
def class32(words):
    need(type(words) is list and len(words)==10,"ten_original_logits")
    values=[f32_value(x) for x in words]
    return max(range(10),key=lambda j:(values[j],-j))
def divided8(word):
    """Exact RNE binary32 division by 8, including signed zero and subnormals."""
    need(uint(word,(1<<32)-1) and ((word>>23)&255)!=255,"finite_feature_word")
    sign=word&(1<<31); e=(word>>23)&255; m=word&((1<<23)-1)
    if e>=4: return word-(3<<23)
    significand=m|(1<<23) if e else m
    shift=4-e if e else 3
    q,r=divmod(significand,1<<shift);half=1<<(shift-1)
    q+=int(r>half or (r==half and q&1))
    return sign|q

def packet(inputs,materials,rowroot):
    need(type(inputs) is list and len(inputs)==2 and all(type(row) is list and len(row)==16
        and all(type(v) is int and 0<=v<=100 for v in row) for row in inputs),"fixed_raw32_pair")
    x=dict(schema="hepta.pen-anchor48.input.v1",phase="anchor48",data_sha256=anchor.DATA_SHA,
        model=list(materials["model"]),inputs=inputs,heads=list(materials["heads"]),
        heads_sha256=anchor.HEAD_PIN["sha256"],checkpoint_root=str(rowroot/"anchor48_parity"),
        deadline_ms=60000,tail_reserve_ms=1000,parity=None)
    raw=canonical(x);need(len(raw)<=262144,"bounded_UJI_stdin")
    return raw

def accept(raw,stdin,inputs,rowroot,deadline):
    need(len(raw)<=STDOUT_CAP,"bounded_native_stdout")
    lines=raw.decode("utf-8").splitlines()
    need(len(lines)==3 and all(len(x.encode())<=65536 for x in lines),"three_complete_native_records")
    records=[anchor.parse(x) for x in lines]
    anchor.envelope(records[:2],"anchor48_post_baseline")
    r=records[2];c=r["core"];s=r["selection"];old=c["original"];v=old["latest"]
    need(r["schema"]=="hepta.pen-anchor48.result.v1" and r["invocation_sha256"]==pin(stdin)["sha256"]
        and r["accepted_by_call_and_fpenv"] is True and r["parity_requested"] is False
        and r["first_error"] is r["delivery_committed"] is r["physical_cost"] is r["quality_certificate"] is None,
        "closed_actual_anchor_without_quality_or_delivery_claim")
    need(r["original_model_load_attempts"]==1 and r["model_load_returned"] is True
        and r["extra_loader_branch_checks"]==r["original_loader_gain_predicates"]==48
        and uint(r["model_load_softplus_branch_upper"],48)
        and r["model_load_softplus_exp_if_returned"]==r["model_load_softplus_ln1p_if_returned"]==
            r["model_load_softplus_branch_upper"],"original_loader_work")
    need(c["started"] is c["prepared"] is c["baseline_complete"] is c["in_memory_complete"] is True
        and c["first_error"] is c["physical_cost"] is None
        and c["checkpoint_root"]==str(rowroot/"anchor48_parity") and uint(c["time_checks"],4),
        "complete_baseline_and_return_before_assessment")
    need(old["done"] is True and old["first_error"] is None and old["admission"]["selected"]==2
        and old["critic_work"]==[0]*6 and old["class_comparisons"]==18
        and v["mode"]=="Complete" and v["paid_mask"]==3 and v["held"]==[0]*15
        and v["limit"]==anchor.ORIGINAL and vector(v["used"],15) and vector(v["remaining"],15)
        and len(v["children"])==2 and all(vector(x["used"],15) for x in v["children"])
        and all(v["used"][i]+v["remaining"][i]==anchor.ORIGINAL[i] and
            sum(x["used"][i] for x in v["children"])==v["used"][i] for i in range(15))
        and v["used"][13]==12 and v["used"][9]==960 and v["used"][10]==48
        and v["control"]["child_begins"]==2 and v["control"]["child_refines"]==12
        and v["control"]["child_emits"]==2
        and [x["state"]["completed_points"] for x in v["children"]]==[4,8]
        and all(x["state"]["mode"]=="Emitted" and x["last_error"] is None for x in v["children"]),
        "all_paid_original_operations_and_15_budget_conservation")
    need([x["state"]["raw_points"] for x in v["children"]]==inputs,"actual_original_inputs")
    original_words=v["output_words"];baseline=[class32(x) for x in original_words]
    need(old["output_classes"]==baseline,"actual_paid_baseline_classes")
    need(s==c["selection"] and s["right_original_f32"]==original_words[1]
        and s["output_classes"][1]==baseline[1] and s["delivery_committed"] is None,
        "original_paid_right_preserved_pathwise")
    w=c["work"];load=c["load"];h=c["head"]
    need(w["limit"]==anchor.EXTRA and vector(w["reserved"],21)
        and all(x<=cap for x,cap in zip(w["reserved"],anchor.EXTRA))
        and w["reserved"][10:]==[0]*11,"complete_optional_budget_and_zero_risk")
    bounded_fields(load,LOAD_CAPS)
    need(load["fit_target_words"] is None and type(c["optional_started"]) is bool,
        "no_RISK_FIT_or_labels_loaded")
    words=v["children"][0]["state"]["sum"]+v["children"][0]["state"]["last"]
    need(len(words)==48,"full_left_retained_sum_last")
    if h["feature_words"] is not None:
        need(h["feature_words"]==[divided8(x) for x in words[:24]]+words[24:],
            "actual_frozen_sum_div8_feature")
    need(uint(h["finite_rows"],10) and type(h["score_words"]) is list and len(h["score_words"])==10,
        "bounded_partial_or_complete_head")
    nfinite=h["finite_rows"]
    finite=[score_word(x) for x in h["score_words"][:nfinite]]
    tail=h["score_words"][nfinite:]
    if tail and tail[0] is not None:
        bad=tail[0]
        need(h["first_error"]=="finite_new_head_score" and type(bad) is str and len(bad)==16
            and set(bad)<=set("0123456789abcdef") and
            ((int.from_bytes(bytes.fromhex(bad),"little")>>52)&2047)==2047
            and all(x is None for x in tail[1:]),"retain_failed_nonfinite_score_before_fallback")
    else:
        need(all(x is None for x in tail),"ordered_partial_score_prefix")
    if s["kind"]=="new_stop4_left_original_stop8_right":
        need(c["optional_started"] is True and c["optional_error"] is None
            and load["started"] is load["wire_headers_complete"] is load["complete"] is True
            and load["first_error"] is None and all(load[k]==v for k,v in LOAD_CAPS.items())
            and h["complete"] is True and h["first_error"] is None and h["stop"]==4
            and h["finite_rows"]==10 and w["reserved"]==anchor.EXTRA
            and s["left_original_f32"] is None and s["left_new_f64_le"]==h["score_words"]
            and s["output_classes"][0]==h["predicted_class"]==
                max(range(10),key=lambda j:(finite[j],-j)),"complete_selected_new_left_head")
        outcome="new_left"
    else:
        need(s["kind"]=="baseline_fallback" and type(c["optional_error"]) is str
            and c["optional_error"] and s["left_original_f32"]==original_words[0]
            and s["left_new_f64_le"] is None and s["output_classes"]==baseline,
            "actual_returned_baseline_fallback_not_imputed_output")
        if not c["optional_started"]:
            need(c["optional_error"]=="optional_skipped_for_finalization_reserve"
                and w["reserved"]==[0]*21 and load["started"] is False,"unstarted_optional_skip")
        outcome="baseline_fallback"
    cp=c["checkpoint"];bounded_fields(cp,CHECKPOINT_CAPS)
    need(all(cp[k] is True for k in ("attempted","created_pending","file_fsync","pending_full_readback",
        "pending_directory_fsync","publish_attempted","published","published_directory_fsync",
        "committed_full_readback","complete")) and cp["first_error"] is cp["close_status"] is None
        and 0<cp["bytes"]<=32768 and cp["sha256"]==s["baseline_sha256"],
        "baseline_persisted_before_optional_work")
    files=anchor.checkpoint_files(rowroot,deadline)
    need(set(files)=={"anchor48_parity/BASELINE.pending.json","anchor48_parity/BASELINE.json"},
        "exact_two_retained_checkpoint_names")
    a,b=(files["anchor48_parity/"+n] for n in ("BASELINE.pending.json","BASELINE.json"))
    need(a["pin"]==b["pin"]==dict(bytes=cp["bytes"],sha256=cp["sha256"])
        and [a["metadata"],b["metadata"]]==
            [x[:7]+[x[7]*1000000000+x[8],x[9]*1000000000+x[10]] for x in cp["final_stamps"]],
        "original_checkpoint_whole_bytes_and_final_metadata")
    _,baseline_raw,meta=bio.read_file(Path(b["path"]),deadline,32768,keep=True,single=False)
    need(meta==b["metadata"] and pin(baseline_raw)==b["pin"],"baseline_for_exact_parent_join")
    saved=anchor.parse(baseline_raw)
    need(saved["schema"]=="hepta.pen-anchor48.baseline.v1" and saved["invocation_sha256"]==pin(stdin)["sha256"]
        and saved["model_sha256"]==anchor.MODEL_PIN["sha256"] and saved["heads_expected_sha256"]==anchor.HEAD_PIN["sha256"]
        and saved["inputs"]==inputs and saved["allocation"]==[4,8] and saved["original"]==old
        and saved["left_sum_last_words"]==words
        and saved["status"]=="internal_baseline_retained_not_external_delivery","same_paid_baseline_record")
    return dict(baseline_classes=baseline,selected_classes=s["output_classes"],outcome=outcome,
        optional_started=c["optional_started"],optional_error=c["optional_error"],
        original_right_words=original_words[1],right_identity=True,input_sha256=sha256(bytes(
            x for row in inputs for x in row)).hexdigest(),stdin_pin=pin(stdin),stdout_pin=pin(raw),
        checkpoint_files=files,baseline_pin=b["pin"],original_used=v["used"],extra_reserved=w["reserved"],
        load_work={k:load[k] for k in LOAD_CAPS},checkpoint_work={k:cp[k] for k in CHECKPOINT_CAPS},
        original_softplus_branches=r["model_load_softplus_branch_upper"],FENV_samples=2,
        class_word_audits=dict(original_F32=20,new_F64=len(finite)),physical_price=None,
        delivery_committed=None,quality_certificate=None)

def run_rows(inference,materials,workspace,env,output,deadline,meter,state,save):
    need(len(inference)==N and not checks.OBSERVED and not checks.RESERVATIONS,"fixed_fresh_200_rows")
    state.update(complete=False,labels_read_attempts=0,predictions=None,
        rows=[dict(index=i,status="not_started",first_error=None) for i in range(N)])
    roots=output/"rows";roots.mkdir(mode=0o700);pen_prepare.sync_dir(output)
    predictions=[]
    for i,inputs in enumerate(inference):
        row=state["rows"][i];row["status"]="started";rowroot=roots/f"{i:03d}"
        try:
            bio.check_time(deadline);rowroot.mkdir(mode=0o700);pen_prepare.sync_dir(roots)
            cp=rowroot/"anchor48_parity";cp.mkdir(mode=0o700);pen_prepare.sync_dir(rowroot)
            stdin=packet(inputs,materials,rowroot);row["stdin_pin"]=pin(stdin)
            name=f"uji200_{i:03d}"
            streams,item=checks.command([materials["binary"]["path"],"--stdin-sha256",pin(stdin)["sha256"]],
                workspace/"codex-rs",env,rowroot,name,deadline,90,STDOUT_CAP,meter,
                stdin=stdin,stderr_cap=STDERR_CAP)
            need(streams["stderr"]==b"","empty_actual_native_stderr")
            summary=accept(streams["stdout"],stdin,inputs,rowroot,deadline)
            evidence={}
            for tail,cap in (("argv.json",8192),("stdin.bin",262144),("stdout.bin",STDOUT_CAP),
                             ("stderr.bin",STDERR_CAP),("receipt.json",1048576)):
                path=rowroot/(name+"."+tail)
                p,_,meta=bio.read_file(path,deadline,max(1,cap))
                evidence[name+"."+tail]=dict(pin=p,metadata=meta)
            need(evidence[name+".stdin.bin"]["pin"]==pin(stdin)
                and all(evidence[name+"."+k+(".json" if k=="receipt" else ".bin")]["pin"]==item[k+"_pin"]
                        for k in ("stdout","stderr","receipt")),"whole_original_Owner_evidence_join")
            summary["Owner_elapsed_ns"]=item["receipt"]["elapsed_ns_before_receipt"]
            row.update(status="complete",summary=summary,evidence=evidence)
            commit=save(f"rows/{i:03d}/ROW.json",row,65536,deadline)
            row["ROW_commit"]=commit
            predictions.append(dict(index=i,baseline_classes=summary["baseline_classes"],
                selected_classes=summary["selected_classes"],outcome=summary["outcome"],
                input_sha256=summary["input_sha256"],ROW_pin=commit["pin"],
                optional_started=summary["optional_started"],original_used=summary["original_used"],
                extra_reserved=summary["extra_reserved"],load_work=summary["load_work"],
                checkpoint_work=summary["checkpoint_work"],Owner_elapsed_ns=summary["Owner_elapsed_ns"]))
            meter.sample(output,deadline,strict=True)
        except BaseException as exc:
            row.update(status="failed",first_error=dict(type=type(exc).__name__,message=str(exc)[:2000]))
            if "ROW_commit" not in row and rowroot.is_dir():
                try: row["ROW_commit"]=save(f"rows/{i:03d}/ROW.json",row,65536,deadline)
                except BaseException as tail:
                    row["partial_save_error"]=dict(type=type(tail).__name__,message=str(tail)[:2000])
            raise
    need(len(predictions)==N==len(checks.OBSERVED) and all(x["complete"] is True for x in checks.OBSERVED)
        and all(r["status"]=="complete" and r.get("ROW_commit") for r in state["rows"]),
        "no_dropped_retried_or_imputed_rows")
    state["predictions"]=save("PREDICTIONS.json",dict(schema="hepta.uji200.predictions.v1",rows=predictions,
        labels_read_attempts=0,model_calls=N,risk_calls=0,fit_calls=0),1048576,deadline)
    state["output_barrier"]=save("OUTPUTS_COMPLETE.json",dict(schema="hepta.uji200.before-labels.v1",
        rows=N,predictions=state["predictions"],ROW_pins=[r["ROW_commit"]["pin"] for r in state["rows"]],
        labels_read_attempts=0,original_Owners_closed=N),262144,deadline)
    state["complete"]=True
    return predictions

def admit_labels(state):
    need(state.get("complete") is True and state["labels_read_attempts"]==0
        and state.get("predictions") and state.get("output_barrier") and len(state["rows"])==N
        and all(r["status"]=="complete" and r.get("ROW_commit") for r in state["rows"])
        and len(checks.OBSERVED)==N and all(x["complete"] is True for x in checks.OBSERVED),
        "all_200_outputs_durable_before_first_labels_read")
    state["labels_read_attempts"]=1
