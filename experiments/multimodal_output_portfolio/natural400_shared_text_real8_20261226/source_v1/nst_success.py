"""Stdlib-only complete hard decision/readback gate; fallback is a valid outcome."""
from fractions import Fraction as Q
import json
import struct
from pathlib import Path
import zipfile
from outer_support import record,checked_manifest,stream_record
from n4_fraction import decode as exact

def _json(path):
    info=record(path)
    if info["bytes"]>16<<20: raise ValueError("Bounded retained result metadata")
    return json.loads(Path(path).read_bytes())

def _word(value):
    if (type(value) is not dict or set(value)!={"bytes","hex","sha256"}
            or value["bytes"]!=8 or type(value["hex"]) is not str or len(value["hex"])!=16):
        raise ValueError("Original summary F64 word")
    from hashlib import sha256
    import math
    raw=bytes.fromhex(value["hex"]);number=struct.unpack("<d",raw)[0]
    if sha256(raw).hexdigest()!=value["sha256"] or not math.isfinite(number):
        raise ValueError("F64 word identity or finiteness")
    return Q.from_float(number)

def _raw(value):
    from hashlib import sha256
    if type(value) is not dict or set(value)!={"bytes","hex","sha256"}:
        raise ValueError("Canonical original byte summary")
    raw=bytes.fromhex(value["hex"])
    if len(raw)!=value["bytes"] or sha256(raw).hexdigest()!=value["sha256"]:
        raise ValueError("Raw summary identity")
    return raw

def archive_matches(path,manifest,expected):
    if record(path)!=expected: raise ValueError("Complete child archive bytes differ")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(manifest["files"])|{"FILE_MANIFEST.json"}:
            raise ValueError("Complete archived prefix membership")
        for name,wanted in manifest["files"].items():
            with z.open(name) as stream: actual=stream_record(stream)
            if actual!=wanted: raise ValueError("Archived original differs: "+name)
        with z.open("FILE_MANIFEST.json") as stream:
            if stream_record(stream)!=record(Path(path).parent/"science"/"FILE_MANIFEST.json"):
                raise ValueError("Archived manifest differs")

def verify(root, plan, commit, bank_root):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    members=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=_json(science/"FILE_MANIFEST.json")
    result=_json(science/"RESULT.json");process=_json(science/"PROCESS.json")
    admission=_json(science/"ADMISSION.json");receipt=_json(root/"science.RECEIPT.json")
    before=_json(science/"ENVIRONMENT_BEFORE.json");after=_json(science/"ENVIRONMENT_AFTER.json")
    if ({str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}
            !=set(members)|{"FILE_MANIFEST.json"} or manifest.get("inventory_errors")!=[]):
        raise ValueError("Complete actual science membership")
    if any((science/name).exists() for name in ("FAILURE.json","records/STORAGE_FAILURE.json")):
        raise ValueError("Failed prefix cannot become a completed evaluation")
    if (result.get("passed") is not True or result.get("source_manifest")!=plan["source_manifest"]
            or result.get("published_commit")!=commit or result.get("schema")!=plan["result_schema"]
            or type(result.get("accepted")) is not bool):
        raise ValueError("Actual fixed evaluation source/scope")
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
            or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
            or receipt.get("passed") is not True or receipt.get("process")!=process
            or receipt.get("finalization_errors")!=[]
            or receipt.get("archive",{}).get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Actual child finalization/archive must succeed")
    archive_matches(root/"science.original.zip",manifest,receipt["archive"]["archive_record"])
    if (record(root/"science.original.zip")["bytes"]>policy["archive_cap"]
            or admission.get("role")!="shared_text_real8_static_interpolation"
            or admission.get("source_manifest")!=plan["source_manifest"]
            or admission.get("published_commit")!=commit or admission.get("bank_root")!=bank_root
            or admission.get("bank_manifest_sha256")!=plan["bank_manifest_sha256"]
            or admission.get("C_binding")!=plan["binding_file"]
            or admission.get("C_binding_canonical_sha256")!=plan["binding_canonical_sha256"]
            or admission.get("accepted_text_binding")!=plan["selected_binding_file"]
            or admission.get("accepted_text_binding_canonical_sha256")!=plan["selected_binding_canonical_sha256"]
            or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
            or admission["limits"].get("requested_limits")!=policy["child_limits"]
            or len(admission["limits"].get("affinity_after",[]))!=1):
        raise ValueError("Actual source/input/limits differ")
    if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
            or after.get("runtime_job_id")!=before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process",{}).get("affinity",[]))!=1
            or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
            or before["process"].get("nice")!=15 or after.get("process",{}).get("nice")!=15
            or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Same-process frozen environment continuity")
    if (result.get("setup_actual")!=plan["expected_setup"]
            or process.get("setup_actual")!=plan["expected_setup"]):
        raise ValueError("One restoration and one fixed shared-text attempt")
    from nst_counts import roles,measured
    from ntx_success import interval_decision
    branch=result.get("branch")
    allowed=("exact_bounded_refusal","rank_deficient","rounded_bounded_refusal",
             "rounded_margin_failure","no_strict_label_improvement","candidate")
    if branch not in allowed:raise ValueError("Declared finite branch")
    calls=result.get("construction",{}).get("calls")
    if type(calls) is not list or not 1<=len(calls)<=2:
        raise ValueError("Exactly one exact call and at most one rounded call")
    exact_call=calls[0]
    if exact_call.get("operation")!="exact":raise ValueError("Original exact-first order")
    er=exact_call["return"];ev=er.get("value")
    rounded=er.get("completed") is True and ev.get("status")=="EXACT_REAL_PROPOSAL"
    if result.get("rounded_called") is not rounded or len(calls)!=1+int(rounded):
        raise ValueError("No skipped or repeated rounded consumer")
    if not er.get("completed"):
        expected_branch="exact_bounded_refusal"
        if er.get("bounded_refusal",{}).get("type")!="CandidateFailure":raise ValueError("Bounded exact refusal")
    elif ev.get("status")=="NOT_FULL_ROW_RANK_FOR_THIS_CONSTRUCTION":
        expected_branch="rank_deficient"
        if ev.get("shared_label_infeasibility_proven") is not False:raise ValueError("Rank scope")
    elif rounded:
        if calls[1].get("operation")!="rounded":raise ValueError("Exact-then-rounded order")
        rr=calls[1]["return"];rv=rr.get("value")
        if not rr.get("completed"):
            expected_branch="rounded_bounded_refusal"
            if rr.get("bounded_refusal",{}).get("type")!="CandidateFailure":raise ValueError("Bounded rounded refusal")
        elif rv.get("status")=="ROUNDING_MARGIN_NOT_PRESERVED":expected_branch="rounded_margin_failure"
        elif rv.get("status")=="F64_WORD_PROPOSAL":
            expected_branch="candidate" if result["labels"]["any_strict_label_improvement"] else "no_strict_label_improvement"
        else:raise ValueError("Original rounded result status")
    else:raise ValueError("Original exact result status")
    if branch!=expected_branch:raise ValueError("Declared branch differs from retained constructor returns")
    candidate=branch=="candidate"
    expected={ "restoration:"+k:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
        for k,v in {"c0_adapter_construct":1,"input_owner":2,"head_owner":2,"core_owner":2}.items()}
    expected["shared_transport:transport_case"]={"requested":4,"attempted":4,"returned":4,"failed":0,"refused_before_call":0}
    expected.update({"natural_shared_text_real8:"+k:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
        for k,v in roles(rounded=rounded,candidate=candidate).items()})
    counts=result["actual_counts"]
    if (counts.get("calls")!=expected or counts.get("retained_by_role")!={k:v["returned"] for k,v in expected.items()}
            or counts.get("logging_errors")!=[] or counts.get("open_call_ids")!=[]
            or counts.get("arithmetic")!={} or counts.get("measured_after_complete_retention")!=measured(candidate)
            or process.get("actual_counts")!=counts or result.get("counts",{}).get("passed") is not True
            or not result["counts"].get("checks") or not all(result["counts"]["checks"].values())):
        raise ValueError("Complete actual paid operator/retention matrix")
    transport=result.get("transport_gate",{})
    if (transport!=_json(science/"TRANSPORT_GATE_RETURNED.json") or transport.get("passed") is not True
            or transport.get("groups")!=4 or transport.get("expected_refusals")!=2
            or len(transport.get("returned_groups",[]))!=4
            or not all(x.get("passed") is True for x in transport["returned_groups"])):
        raise ValueError("Four new pure reversible transport groups")
    prior=result.get("prior_pure8_gate",{})
    if (prior!=_json(science/"PRIOR_PURE8_ADMISSION.json") or prior.get("passed") is not True
            or prior.get("source_manifest")!=plan["pure8_source_manifest"]
            or prior.get("evidence")!=plan["pure8_evidence"]
            or prior.get("old_qualification_calls")!=0):
        raise ValueError("Explicit prior pure8 success, no replay")
    gate=result.get("selected_input_gate",{})
    if (gate!=_json(science/"SELECTED_INPUT_RETURNED.json")
            or gate.get("binding_sha256")!=plan["selected_binding_canonical_sha256"]
            or gate.get("source_commit")!=plan["selected_source_commit"]
            or gate.get("source_manifest")!=plan["selected_source_manifest"]
            or gate.get("selected_owner")!=plan["selected_owner"]):
        raise ValueError("Actual accepted-owner original admission")
    p=result.get("original_C_provenance",{})
    if (p.get("split")!="train" or p.get("source_manifest")!=plan["C_source_manifest"]
            or p.get("gate",{}).get("binding_sha256")!=plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False or p.get("new_models")!=0
            or p.get("new_codec_calls")!=0 or p.get("new_initializers")!=0):
        raise ValueError("Original C recovery scope")
    for key in plan["zero_result_fields"]:
        if type(result.get(key)) is not int or result[key]!=0:raise ValueError("Forbidden work: "+key)
    if (result.get("parameter_words")!=825327 or result.get("allowed_edit_words")!=1598
            or result.get("original_owner_identity")!=plan["selected_owner"]):
        raise ValueError("Original complete owner and authorized1598 words")
    order=result["target_order"]
    if order.get("generated_before_new_targets") is not True or order.get("target_reads")!=0 or order.get("early_target_events")!=[]:
        raise ValueError("Current complete hard generation before new targets")
    current=result["current_check"]
    if (current.get("passed") is not True or not current.get("checks") or not all(current["checks"].values())
            or _raw(result["fixed_historical_B_word"])!=_raw(plan["historical_B_word"])
            or _raw(current["prior_ce_word"])!=_raw(plan["accepted_static_CE_word"])):
        raise ValueError("Current actual baseline and immutable historical B")
    features=result["feature_binding"]
    raw=_raw(features["feature_bytes_f64le"])
    from hashlib import sha256
    if (len(raw)!=1024 or sha256(raw).hexdigest()!=features["feature_sha256"]
            or raw!=_raw(current["feature_bytes_f64le"]) or features["same_word_checks"] is not True
            or features["owner"]!=plan["selected_owner"]):
        raise ValueError("Actual/saved128 feature word equality")
    words=[[struct.unpack("<d",raw[8*(16*i+j):8*(16*i+j+1)])[0].hex() for j in range(16)] for i in range(8)]
    labels=result["labels"];wanted_labels=[]
    if (features["feature_words"]!=words or labels.get("position")!=1
            or len(labels.get("tables",[]))!=8 or labels.get("table_returns")!=8):
        raise ValueError("Full eight fixed-position original tables/features")
    for i,table in enumerate(labels["tables"]):
        distances=table["distances"];old=_raw(table["source"])[1]
        if table["ascii_order"]!=list(range(33,127)) or len(distances)!=94 or old!=105:
            raise ValueError("Original fixed label menu")
        best=min(distances)
        code=old if distances[old-33]==best else next(c for c,d in zip(range(33,127),distances) if d==best)
        wanted_labels.append(code)
        if labels["exact_rows"][i]["new_code"]!=code:raise ValueError("Saved per-row minimum")
    if labels["labels"]!=wanted_labels or labels["any_strict_label_improvement"] is not any(c!=105 for c in wanted_labels):
        raise ValueError("Deterministic current-first label ties")
    if er.get("completed") and (ev.get("labels")!=wanted_labels or ev.get("feature_words")!=words):
        raise ValueError("Exact construction request binding")
    if rounded and calls[1]["return"].get("completed"):
        rv=calls[1]["return"]["value"]
        if rv.get("labels")!=wanted_labels or rv.get("source_feature_words")!=words:
            raise ValueError("Rounded consumer request binding")
    decision=result["decision"]
    if not candidate:
        accepted=False
        if (decision.get("accepted") is not False or decision.get("fallback_reason")!=branch
                or decision.get("shared_label_infeasibility_proven") is not False
                or result.get("candidate_owner_identity") is not None or result.get("owner_change") is not None):
            raise ValueError("Unproven constructor outcome must retain original owner")
    else:
        if decision.get("invariants_passed") is not True or not decision.get("invariants") or not all(decision["invariants"].values()):
            raise ValueError("Complete actual owner/copy/fee invariants")
        old=_word(decision["current_ce_word"]);new=_word(decision["candidate_ce_word"]);B=_word(decision["fixed_baseline_ce_word"])
        interval=interval_decision(decision["strict_interval_gate"],B)
        rows=decision["per_row"]
        if len(rows)!=8:raise ValueError("All eight actual hard returns")
        matched=[];margins=[];nondecrease=[]
        for i,row in enumerate(rows):
            pred=row["exact_prediction"];q=tuple(exact(x) for x in row["candidate_quality"]["per_modality"])
            oq=tuple(exact(x) for x in row["original_quality"]["per_modality"])
            payload=_raw(row["candidate_text"]);before_payload=_raw(row["original_text"])
            code=wanted_labels[i]
            logits=tuple(Q.from_float(float.fromhex(x)) for x in row["actual_F64_logits_word_hex"])
            if len(logits)!=94:raise ValueError("All94 actual machine logits")
            margin=min(logits[code-33]-x for c,x in enumerate(logits) if c!=code-33)
            gross=sum(q,Q())/8+min(q)/2;oldgross=sum(oq,Q())/8+min(oq)/2
            fee=exact(row["candidate_fees"]["external_total_fee"])
            match=(payload==_raw(pred["text_payload"]) and q[0]==exact(pred["text_q"])
                and q[1:]==tuple(exact(x) for x in pred["other_q"]) and gross==exact(pred["joint"])
                and fee==exact(pred["fee"]) and gross-fee==exact(pred["net"]))
            if (row["row"]!=i or row["desired_code"]!=code or row["position"]!=1
                    or len(payload)!=len(before_payload)
                    or any(a!=b for j,(a,b) in enumerate(zip(payload,before_payload)) if j!=1)
                    or row["actual_text_prediction_matches"] is not match
                    or exact(row["actual_F64_logits_margin"])!=margin
                    or row["actual_strict_winner"] is not (margin>0)
                    or row["per_row_gross_nondecreasing"] is not (gross>=oldgross)):
                raise ValueError("Actual retained hard prediction/logit decision")
            matched.append(match);margins.append(margin>0);nondecrease.append(gross>=oldgross)
        tests={"actual_all8_labels_and_quality":all(matched),"actual_all8_strict_logit_winners":all(margins),
            "actual_all8_gross_nondecreasing":all(nondecrease),"strict_complete8_F64_CE_gain":new-old>Q(1,10**12),
            "fixed_B_F64_floor":new>=B,
            "strict_complete8_F64_NDU_gain":_word(decision["candidate_ndu_word"])-_word(decision["current_ndu_word"])>Q(1,10**12),
            "strict_real_three_gate":interval}
        accepted=all(tests.values())
        if decision.get("acceptance_tests")!=tests or decision.get("accepted") is not accepted:
            raise ValueError("Independent full-cohort hard and exact-real decision")
    selected=result["candidate_owner_identity"] if accepted else plan["selected_owner"]
    if (result.get("accepted") is not accepted or result.get("selected_owner_identity")!=selected
            or result.get("original_owner_retained_on_nonadoption") is not (not accepted)
            or result.get("outer_success_required_before_selected_owner_use") is not True):
        raise ValueError("Actual acceptance/fallback mapping")
    index=science/"COMPLETE_READBACKS.json"
    if record(index)!=result.get("complete_readbacks"):raise ValueError("Complete readback index")
    names=[x["capture"] for x in _json(index)]
    stages=[x["capture"] for x in result["construction"]["stages"]]
    if (len(names)!=result["major_readback_count"]+result["math_stage_readback_count"]
            or result["math_stage_readback_count"]!=len(stages) or len(set(names))!=len(names)
            or any(x not in names for x in stages+[result["selected_owner_capture"],order["tree_capture"],order["emission_capture"]])):
        raise ValueError("Actual complete mathematical and physical major readbacks")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
        "science_file_manifest":mf,"selected_owner_identity":selected,"accepted":accepted,
        "archive_sha_and_eof_crc_rechecked":True,"no_model_or_solver_reexecution":True}
