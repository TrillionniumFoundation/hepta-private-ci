"""Stdlib-only complete combination gate; an ordinary rejection retains text."""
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

def verify(root,plan,commit,bank_root):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    members=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=_json(science/"FILE_MANIFEST.json");result=_json(science/"RESULT.json")
    process=_json(science/"PROCESS.json");admission=_json(science/"ADMISSION.json")
    receipt=_json(root/"science.RECEIPT.json")
    before=_json(science/"ENVIRONMENT_BEFORE.json");after=_json(science/"ENVIRONMENT_AFTER.json")
    if ({str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}!=set(members)|{"FILE_MANIFEST.json"}
            or manifest.get("inventory_errors")!=[]):
        raise ValueError("Complete actual science membership")
    if any((science/name).exists() for name in ("FAILURE.json","records/STORAGE_FAILURE.json")):
        raise ValueError("A failed prefix cannot adopt a combined owner")
    if (result.get("passed") is not True or result.get("source_manifest")!=plan["source_manifest"]
            or result.get("published_commit")!=commit or result.get("schema")!=plan["result_schema"]
            or result.get("completed_rejection_is_successful_evaluation") is not True
            or result.get("automatic_deployment") is not False
            or result.get("outer_success_required_before_adoption") is not True
            or result.get("fatal_fallback_is_text_incumbent") is not True):
        raise ValueError("Complete fixed combination source/scope")
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
            or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
            or receipt.get("passed") is not True or receipt.get("process")!=process
            or receipt.get("finalization_errors")!=[] or receipt.get("archive",{}).get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Child finalization and complete original archive must succeed")
    archive_matches(root/"science.original.zip",manifest,receipt["archive"]["archive_record"])
    if (record(root/"science.original.zip")["bytes"]>policy["archive_cap"]
            or admission.get("role")!="accepted_text_image_combination_static8"
            or admission.get("source_manifest")!=plan["source_manifest"]
            or admission.get("published_commit")!=commit or admission.get("bank_root")!=bank_root
            or admission.get("bank_manifest_sha256")!=plan["bank_manifest_sha256"]
            or admission.get("C_binding")!=plan["binding_file"]
            or admission.get("C_binding_canonical_sha256")!=plan["binding_canonical_sha256"]
            or admission.get("accepted_text_binding")!=plan["selected_binding_file"]
            or admission.get("accepted_text_binding_canonical_sha256")!=plan["selected_binding_canonical_sha256"]
            or admission.get("accepted_image_binding")!=plan["image_binding_file"]
            or admission.get("accepted_image_binding_canonical_sha256")!=plan["image_binding_canonical_sha256"]
            or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
            or admission["limits"].get("requested_limits")!=policy["child_limits"]
            or len(admission["limits"].get("affinity_after",[]))!=1):
        raise ValueError("Actual source/original inputs/resource limits differ")
    if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
            or after.get("runtime_job_id")!=before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process",{}).get("affinity",[]))!=1
            or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
            or before["process"].get("nice")!=15 or after.get("process",{}).get("nice")!=15
            or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Same-process frozen environment continuity")
    if result.get("setup_actual")!=plan["expected_setup"] or process.get("setup_actual")!=plan["expected_setup"]:
        raise ValueError("One restoration per owner and one fixed combination")
    counts=result["actual_counts"];expected=plan["expected_calls"]
    if (counts.get("calls")!=expected or counts.get("retained_by_role")!={k:v["returned"] for k,v in expected.items()}
            or counts.get("logging_errors")!=[] or counts.get("open_call_ids")!=[]
            or counts.get("arithmetic")!={} or counts.get("measured_after_complete_retention")!=plan["expected_measured"]
            or process.get("actual_counts")!=counts or result.get("counts",{}).get("passed") is not True
            or not result["counts"].get("checks") or not all(result["counts"]["checks"].values())
            or result["counts"]["actual"]["calls"]!=expected or result["counts"]["expected_calls"]!=expected):
        raise ValueError("Complete actual operators/returned examples/retention acknowledgements")
    if (result.get("text_owner_identity")!=plan["selected_owner"]
            or result.get("image_owner_identity")!=plan["image_owner"]
            or result.get("original_C_owner_identity")!=plan["original_C_owner"]
            or result.get("parameter_words")!=825327 or result.get("authorized_image_slots_copied")!=51
            or result.get("text_slots_retained_from_accepted_owner")!=1598):
        raise ValueError("Separate actual text/image/C parameter identity")
    for key in plan["zero_result_fields"]:
        if type(result.get(key)) is not int or result[key]!=0:raise ValueError("Unexpected work: "+key)
    for name,prefix,filename in (("text_input_gate","selected","SELECTED_INPUT_RETURNED.json"),
                                 ("image_input_gate","image","IMAGE_INPUT_RETURNED.json")):
        gate=result[name]
        if (gate!=_json(science/filename) or gate.get("binding_sha256")!=plan[prefix+"_binding_canonical_sha256"]
                or gate.get("source_commit")!=plan[prefix+"_source_commit"]
                or gate.get("source_manifest")!=plan[prefix+"_source_manifest"]
                or gate.get("selected_owner")!=plan[prefix+"_owner"]):
            raise ValueError("Both prior accepted original gates")
    p=result["original_C_provenance"]
    if (p.get("split")!="train" or p.get("source_manifest")!=plan["C_source_manifest"]
            or p.get("gate",{}).get("binding_sha256")!=plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False or p.get("new_models")!=0
            or p.get("new_codec_calls")!=0 or p.get("new_initializers")!=0):
        raise ValueError("Unchanged original C provenance")
    order=result["target_order"]
    if (order.get("all_new_generations_before_target_read") is not True
            or order.get("target_reads")!=0 or order.get("target_events")!=[]
            or result.get("reference_semantics_after_both_generations") is not True):
        raise ValueError("Both complete generations must precede target/reference semantics")
    m=result["materialization"]
    if (m.get("passed") is not True or not m.get("checks") or not all(m["checks"].values())
            or m.get("copied_parameter_slots")!=51 or m.get("text_authorized_slots_retained")!=1598
            or m.get("computed_bias_or_refit") is not False or m.get("new_training_or_search") is not False
            or m.get("source_text_owner")!=plan["selected_owner"] or m.get("source_image_owner")!=plan["image_owner"]
            or m["change_from_text"].get("unselected_changed_words")!=0
            or m["change_from_text"].get("allowed_words")!=51
            or m.get("candidate_parameters")!=result["candidate_parameters"]):
        raise ValueError("Bytes-only fixed head composition")
    initial=result["initial_check"]
    if (initial.get("passed") is not True or not initial.get("checks") or not all(initial["checks"].values())
            or exact(initial["fixed_tolerance"])!=Q(1,10**12)
            or _raw(initial["original_CE_word"])!=_raw(plan["accepted_static_CE_word"])
            or _raw(initial["original_NDU_word"])!=_raw(plan["accepted_static_NDU_word"])
            or abs(_word(initial["actual_CE_word"])-_word(initial["original_CE_word"]))>Q(1,10**12)
            or abs(_word(initial["actual_NDU_word"])-_word(initial["original_NDU_word"]))>Q(1,10**12)):
        raise ValueError("The original accepted text static law was not reproduced")
    d=result["decision"];hard=d["hard_report"];real=d["real_certificate"]
    if (hard.get("invariants_passed") is not True or not hard.get("invariants") or not all(hard["invariants"].values())
            or len(hard.get("per_row",[]))!=8 or exact(hard["delta"])!=Q(1,10**12)
            or hard.get("text_rowwise_Pareto_requirement") is not False
            or hard.get("independent_acceptance_implies_combined_ge_text") is not False):
        raise ValueError("Actual full modality/owner/readout/target/fee invariants")
    oldce,newce,B=(_word(hard[k]) for k in ("text_CE_word","combined_CE_word","fixed_historical_B_word"))
    tests={"strict_all8_CE_improvement":newce-oldce>Q(1,10**12),"fixed_historical_B_word_floor":newce>=B}
    if (hard.get("acceptance_tests")!=tests or hard.get("F64_passed") is not all(tests.values())
            or exact(hard["combined_CE_minus_text"])!=newce-oldce
            or exact(hard["combined_CE_minus_B_word"])!=newce-B
            or _raw(hard["fixed_historical_B_word"])!=_raw(plan["historical_B_word"])
            or _raw(result["fixed_historical_B_word"])!=_raw(plan["historical_B_word"])):
        raise ValueError("Original-word F64 acceptance or unchanged B")
    old_lower=exact(real["old_moment_lower"]);new_upper=exact(real["new_moment_upper"])
    history_lower=exact(real["historical_moment_lower"]);gain_upper=exact(real["e_to_4delta_upper"])
    floor_lower=exact(real["e_to_minus4baseline_lower"])
    interval_tests=(new_upper*gain_upper<=old_lower,new_upper<=floor_lower,new_upper<=history_lower)
    if (not all(x>0 for x in (old_lower,new_upper,history_lower,gain_upper,floor_lower))
            or exact(real["delta"])!=Q(1,10**12) or exact(real["baseline_exact_word_value"])!=B
            or real.get("certified") is not all(interval_tests)
            or real.get("true_CE_improves_by_at_least_delta") is not interval_tests[0]
            or real.get("true_CE_at_least_fixed_word_baseline") is not interval_tests[1]
            or real.get("true_CE_at_least_original_historical_real_CE") is not interval_tests[2]
            or real.get("enclosures_requested")!=26 or real.get("enclosures_returned")!=26
            or real.get("series_steps_returned")!=832 or real.get("math_exp_calls")!=0 or real.get("math_log_calls")!=0
            or not 1768<=real.get("directed_divisions_returned",-1)<=1818):
        raise ValueError("Complete outward empirical real acceptance gate")
    accepted=hard["F64_passed"] and real["certified"]
    selected=result["candidate_owner_identity"] if accepted else plan["selected_owner"]
    if (type(result.get("accepted")) is not bool or result["accepted"] is not accepted
            or d.get("accepted") is not accepted or d.get("selected_owner_identity")!=selected
            or result.get("selected_owner_identity")!=selected or d.get("candidate_owner_identity")!=result["candidate_owner_identity"]
            or d.get("text_fallback_identity")!=plan["selected_owner"]
            or d.get("ordinary_rejection_keeps_text") is not (not accepted)
            or d.get("fatal_fallback_always_text") is not True or d.get("outer_success_required_before_adoption") is not True
            or result["selected_parameters"]!=(result["candidate_parameters"] if accepted else plan["selected_parameters"])):
        raise ValueError("Only all-gates acceptance may adopt; otherwise text is retained")
    captures=[]
    for key,owner in (("initial",plan["selected_owner"]),("candidate",result["candidate_owner_identity"])):
        s=result[key];metrics=s["metrics"]
        if (s.get("owner_identity")!=owner or s.get("mode")!="static" or len(s.get("paths",[]))!=1
                or s["paths"][0]["history"]!=[] or metrics.get("nodes_per_context")!=1
                or metrics.get("context_count")!=8 or metrics.get("c0_scalar_forward_calls")!=0
                or metrics.get("maximum_path_units")!=15 or s["actual_forward_ledger"]["qvi_tick_examples"]!=0
                or len(s["paths"][0]["rows"])!=8):
            raise ValueError("Two actual complete static8 trees")
        for i,row in enumerate(s["paths"][0]["rows"]):
            quality=tuple(exact(x) for x in row["quality"]["per_modality"])
            gross=exact(row["gross"]);fee=row["fees"]
            if (row["row"]!=i or row["bank_index"]!=i+8 or len(quality)!=4 or any(not 0<=x<=1 for x in quality)
                    or sum(quality,Q())/8+min(quality)/2!=gross
                    or gross-exact(fee["external_total_fee"])!=exact(row["net"])
                    or fee["abstract_path_units"]!=15 or fee["mode"]!="static" or len(row["payloads"])!=4):
                raise ValueError("All-row hard score and full static tariff")
        captures.extend(s["captures"].values())
    if (result["initial"]["input_identity"]!=result["candidate"]["input_identity"]
            or result["initial"]["kernel_identity"]!=result["candidate"]["kernel_identity"]
            or _raw(result["initial"]["external_CE_word"])!=_raw(hard["text_CE_word"])
            or _raw(result["candidate"]["external_CE_word"])!=_raw(hard["combined_CE_word"])
            or _raw(result["initial"]["recursive_NDU_word"])!=_raw(hard["text_NDU_word"])
            or _raw(result["candidate"]["recursive_NDU_word"])!=_raw(hard["combined_NDU_word"])):
        raise ValueError("Same input/kernel and reported actual objective words")
    for i,row in enumerate(hard["per_row"]):
        tq,iq,cq,bq=(tuple(exact(x) for x in row[k]["per_modality"])
            for k in ("text_quality","image_quality","original_C_quality","combined_quality"))
        if (row["row"]!=i or row["bank_index"]!=i+8 or not all(row["checks"].values())
                or bq!=(tq[0],iq[1],tq[2],tq[3]) or tq[0]<cq[0] or tq[1:]!=cq[1:]
                or tuple(iq[k] for k in (0,2,3))!=tuple(cq[k] for k in (0,2,3))
                or exact(row["combined_net"])<exact(row["image_net"])):
            raise ValueError("Conditional combined-versus-image monotonicity witness")
    if (result["bank_postcheck"]["target_reads"]!=32 or result["bank_postcheck"]["new_foundation_forwards"]!=0
            or any(row["index"] not in range(8,16) for row in result["bank_postcheck"]["reads"])):
        raise ValueError("Train8-only actual target/bank work")
    path=science/"COMPLETE_READBACKS.json"
    if record(path)!=result.get("complete_readbacks"):raise ValueError("Complete return readback index identity")
    readbacks=_json(path);names=[row["capture"] for row in readbacks]
    required=captures+[result["selected_owner_capture"],result["candidate_owner_capture"]]+[
        order[k] for k in ("text_tree_capture","text_emission_capture","combined_tree_capture","combined_emission_capture")]
    if (len(names)!=result.get("major_readback_count") or len(set(names))!=len(names) or any(n not in names for n in required)):
        raise ValueError("All complete tree/score/objective/selected-owner original returns must read back")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
        "science_file_manifest":mf,"selected_owner_identity":selected,"accepted":accepted,
        "archive_sha_and_eof_crc_rechecked":True,"scope":"Only this fixed train8 composition; rejection retains text"}
