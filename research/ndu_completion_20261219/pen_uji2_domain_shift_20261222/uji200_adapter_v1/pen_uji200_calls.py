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
