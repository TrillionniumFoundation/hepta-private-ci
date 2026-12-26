"""Stdlib-only success gate; a negative pilot outcome can still complete."""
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

def selection(result):
    import math
    rows=result.get("complete95_f64_moments")
    if type(rows) is not list or len(rows)!=95:raise ValueError("Complete incumbent+ASCII94")
    values=[]
    for i,row in enumerate(rows):
        code=None if i==0 else i+32
        value=row.get("moment")
        if (row.get("ordinal")!=i or row.get("code")!=code
                or type(value) is not float or not math.isfinite(value) or value<=0
                or value.hex()!=row.get("moment_f64_hex")):
            raise ValueError("Original complete ordered F64 proposal")
        values.append(Q.from_float(value))
    selected=min(range(95),key=lambda i:(values[i],i))
    code=rows[selected]["code"]
    if result.get("chosen_ordinal")!=selected or result.get("chosen_code")!=code:
        raise ValueError("Exact retained-word tie selection")
    return selected,code

def interval_decision(value,baseline):
    if (value.get("baseline_exact_word_value") is None
            or exact(value["baseline_exact_word_value"])!=baseline
            or exact(value["delta"])!=Q(1,10**12)
            or value.get("enclosures_requested")!=26 or value.get("enclosures_returned")!=26
            or value.get("series_steps_returned")!=832
            or not 1768<=value.get("directed_divisions_returned",-1)<=1820):
        raise ValueError("Original full26 exact gate contract")
    new=exact(value["new_moment_upper"]);old=exact(value["old_moment_lower"])
    hist=exact(value["historical_moment_lower"]);growth=exact(value["e_to_4delta_upper"])
    bound=exact(value["e_to_minus4baseline_lower"])
    if any(v<=0 for v in (new,old,hist,growth,bound)):raise ValueError("Positive retained enclosure endpoints")
    tests={"true_CE_at_least_original_historical_real_CE":new<=hist,
      "true_CE_improves_by_at_least_delta":new*growth<=old,
      "true_CE_at_least_fixed_word_baseline":new<=bound}
    if any(value.get(k) is not v for k,v in tests.items()) or value.get("certified") is not all(tests.values()):
        raise ValueError("Retained exact interval decision")
    return all(tests.values())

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

def verify(root,plan,commit,bank_root):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    members=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=_json(science/"FILE_MANIFEST.json")
    result=_json(science/"RESULT.json");process=_json(science/"PROCESS.json")
    admission=_json(science/"ADMISSION.json");receipt=_json(root/"science.RECEIPT.json")
    before=_json(science/"ENVIRONMENT_BEFORE.json");after=_json(science/"ENVIRONMENT_AFTER.json")
    actualfiles={str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}
    if actualfiles!=set(members)|{"FILE_MANIFEST.json"} or manifest.get("inventory_errors")!=[]:
        raise ValueError("Complete actual science membership")
    if any((science/name).exists() for name in ("FAILURE.json","records/STORAGE_FAILURE.json")):
        raise ValueError("A failed prefix cannot be admitted")
    if (result.get("passed") is not True or result.get("source_manifest")!=plan["source_manifest"]
            or result.get("published_commit")!=commit or result.get("schema")!=plan["result_schema"]
            or type(result.get("accepted")) is not bool):
        raise ValueError("Complete fixed pilot result/source required")
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
            or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
            or receipt.get("passed") is not True or receipt.get("process")!=process
            or receipt.get("finalization_errors")!=[]
            or receipt.get("archive",{}).get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Actual child finalization/archive must pass")
    archive_matches(root/"science.original.zip",manifest,receipt["archive"]["archive_record"])
    if (record(root/"science.original.zip")["bytes"]>policy["archive_cap"]
            or admission.get("role")!="single_input_text_position_train8_pilot"
            or admission.get("source_manifest")!=plan["source_manifest"]
            or admission.get("published_commit")!=commit
            or admission.get("bank_root")!=bank_root
            or admission.get("bank_manifest_sha256")!=plan["bank_manifest_sha256"]
            or admission.get("C_binding")!=plan["binding_file"]
            or admission.get("C_binding_canonical_sha256")!=plan["binding_canonical_sha256"]
            or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
            or admission["limits"].get("requested_limits")!=policy["child_limits"]
            or len(admission["limits"].get("affinity_after",[]))!=1):
        raise ValueError("Actual fixed source/input/limits admission differs")
    if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
            or after.get("runtime_job_id")!=before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process",{}).get("affinity",[]))!=1
            or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
            or before["process"].get("nice")!=15 or after.get("process",{}).get("nice")!=15
            or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Original same-process environment continuity")
    if result.get("setup_actual")!=plan["expected_setup"] or process.get("setup_actual")!=plan["expected_setup"]:
        raise ValueError("Single actual original recovery and pilot are required")
    ordinal,code=selection(result)
    branch="incumbent" if code is None else "candidate"
    if result.get("branch")!=branch or result.get("proposal_status")!="unadopted_proposal":
        raise ValueError("One complete proposal and actual branch")
    if result.get("proposal_primitive_counts")!={"exp_attempts":760,"exp_returns":760,"fsum_attempts":95,"fsum_returns":95}:
        raise ValueError("760 exp/95 fsum actual returns")
    counts=result["actual_counts"];expected=plan["expected_calls"][branch]
    if (counts.get("calls")!=expected or counts.get("logging_errors")!=[]
            or counts.get("open_call_ids")!=[] or counts.get("arithmetic")!={}
            or counts.get("retained_by_role")!={k:v["returned"] for k,v in expected.items()}
            or counts.get("measured_after_complete_retention")!=plan["expected_measured"][branch]
            or process.get("actual_counts")!=counts
            or result.get("counts",{}).get("passed") is not True
            or not result["counts"].get("checks") or not all(result["counts"]["checks"].values())):
        raise ValueError("Actual complete paid calls and retention")
    c=result["counts"];r=c.get("proposal_retention",{})
    if (c.get("branch")!=branch or c.get("static_batches")!=(1 if code is None else 2)
            or r.get("callbacks_entered")!=1919 or r.get("captures_acknowledged")!=1919
            or r.get("returned_values_observed_at_callback")!={"distance_returns":8,"reference_returns":0,
                "exp_returns":760,"fsum_returns":95,"refusal_exceptions":0,"sink_exception_records":0}):
        raise ValueError("Full proposal prefix and actual branch")
    p=result.get("original_C_provenance",{})
    if (p.get("split")!="train" or p.get("source_manifest")!=plan["C_source_manifest"]
            or p.get("gate",{}).get("binding_sha256")!=plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False or p.get("new_models")!=0
            or p.get("new_codec_calls")!=0 or p.get("new_initializers")!=0):
        raise ValueError("Original C successful recovery scope")
    initial=result.get("initial_baseline_comparison",{})
    if initial.get("passed") is not True or not initial.get("checks") or not all(initial["checks"].values()):
        raise ValueError("Original C actual8 baseline check")
    if result.get("parameter_words")!=825327 or result.get("allowed_edit_words")!=1598:
        raise ValueError("Full owner and active94x17 layout")
    for name in plan["zero_result_fields"]:
        if type(result.get(name)) is not int or result[name]!=0:raise ValueError("Forbidden work: "+name)
    if result.get("new_dynamic_or_generalization_claim") is not False:raise ValueError("Exposed static scope")
    geometry=result["input_only_position"]
    position=geometry["position"];common=geometry["common_missing_bytes"]
    if (type(position) is not int or not 0<=position<63 or type(common) is not list
            or not common or common!=sorted(set(common)) or position!=common[0]
            or geometry.get("position_search_using_targets") is not False or geometry.get("eval_reads")!=0):
        raise ValueError("Original input-only fixed position")
    gro=geometry["rows"]
    if type(gro) is not list or len(gro)!=8 or any(position not in row["missing_bytes"] for row in gro):
        raise ValueError("Common one-byte missing position")
    decision=result["decision"]
    if code is None:
        if (decision.get("kind")!="incumbent" or decision.get("accepted") is not False
                or decision.get("unchanged") is not True
                or decision.get("second_static_batch_executed") is not False
                or decision.get("strict_interval_calls")!=0 or c.get("interval_counts","absent") is not None
                or result.get("candidate_owner_identity","absent") is not None
                or result.get("owner_change","absent") is not None
                or result.get("same_candidate_owner_static_evaluated") is not False):
            raise ValueError("No duplicate generation or constructed owner on incumbent")
        accepted=False
    else:
        if (decision.get("position")!=position or decision.get("chosen_code")!=code
                or decision.get("invariants_passed") is not True
                or not decision.get("invariants") or not all(decision["invariants"].values())):
            raise ValueError("Actual whole-owner/hard-output invariants")
        old=_word(decision["initial_ce_word"]);new=_word(decision["candidate_ce_word"])
        base=_word(decision["fixed_baseline_ce_word"])
        rows=decision.get("per_row")
        if type(rows) is not list or len(rows)!=8:raise ValueError("Complete actual eight hard rows")
        predictions=[]
        for i,row in enumerate(rows):
            pred=row["exact_prediction"];q=tuple(exact(v) for v in row["candidate_quality"]["per_modality"])
            raw=_raw(row["candidate_text"]);previous=_raw(row["original_text"])
            fee=exact(row["candidate_fees"]["external_total_fee"])
            matched=(raw==_raw(pred["text_payload"]) and q[0]==exact(pred["text_q"])
               and q[1:]==tuple(exact(v) for v in pred["other_q"])
               and sum(q,Q())/8+min(q)/2==exact(row["candidate_gross"])==exact(pred["joint"])
               and fee==exact(pred["fee"])
               and exact(row["candidate_gross"])-fee==exact(row["candidate_net"])==exact(pred["net"]))
            if (row.get("row")!=i or row.get("bank_index")!=8+i or row.get("position")!=position
                    or row.get("selected_code")!=code or row.get("observed_missing") is not True
                    or row.get("actual_full_text_prediction_matches") is not matched
                    or len(raw)!=len(previous)
                    or any(a!=b for k,(a,b) in enumerate(zip(raw,previous)) if k!=position)):
                raise ValueError("Original actual text/prediction binding")
            predictions.append(matched)
        interval=interval_decision(decision["strict_interval_gate"],base)
        tests={"actual_full8_text_and_exact_joint_prediction":all(predictions),
          "strict_complete8_F64_CE_gain":new-old>Q(1,10**12),
          "fixed_historical_B_F64_floor":new>=base,"strict_interval_gate_returned":interval}
        accepted=all(tests.values())
        if (decision.get("acceptance_tests")!=tests or decision.get("accepted") is not accepted
                or result.get("same_candidate_owner_static_evaluated") is not True):
            raise ValueError("Actual reported-word and strict interval acceptance")
    if result.get("accepted") is not accepted:raise ValueError("Actual branch acceptance")
    selected=result["candidate_owner_identity"] if accepted else result["original_owner_identity"]
    if (result.get("selected_owner_identity")!=selected
            or result.get("original_owner_retained_on_rejection") is not (not accepted)
            or result.get("outer_success_required_before_selected_owner_use") is not True):
        raise ValueError("Original fallback/selected owner")
    gate=result.get("pure_gate_admission")
    if gate!=_json(science/"PURE_GATE_ADMISSION_RETURNED.json") or gate.get("passed") is not True:
        raise ValueError("Both successful original pure gates")
    binding_copy=record(root/"QUALIFICATION_BINDING.original.json")
    if (gate.get("binding")!=binding_copy
            or admission.get("qualification_binding_sha256")!=binding_copy["sha256"]
            or _json(root/"OUTER_ADMISSION.json").get("qualification_binding_sha256")!=binding_copy["sha256"]):
        raise ValueError("Actual root-approved prior qualification binding")
    for key,wanted in plan["pure_source_manifests"].items():
        if gate.get("gates",{}).get(key,{}).get("source_manifest")!=wanted:
            raise ValueError("Unchanged qualified primitive source")
    path=science/"COMPLETE_READBACKS.json"
    if record(path)!=result.get("complete_readbacks"):raise ValueError("Complete readback index identity")
    readbacks=_json(path)
    if (not readbacks or len(readbacks)!=result["major_readback_count"]+1919
            or result.get("text_callback_readback_count")!=1919
            or len({v["capture"] for v in readbacks})!=len(readbacks)
            or result.get("selected_owner_capture") not in {v["capture"] for v in readbacks}
            or {v["capture"] for v in readbacks if v["capture"].startswith("text_")}!={"text_"+str(i).zfill(6) for i in range(1,1920)}):
        raise ValueError("Complete major and1919 proposal returns")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
      "science_file_manifest":mf,"selected_owner_identity":selected,"accepted":accepted,
      "archive_sha_and_eof_crc_rechecked":True,"scope":"Retained actual result gate; no model/codec replay"}
