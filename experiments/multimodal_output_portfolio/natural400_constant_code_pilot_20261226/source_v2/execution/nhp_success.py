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

def enumeration_gate(result, plan):
    data = result.get("constant_enumeration", {})
    rows = data.get("scores")
    if type(rows) is not list or len(rows) != 257:
        raise ValueError("Complete original incumbent and256 constant scores")
    moments = []
    for i, row in enumerate(rows):
        if (type(row) is not dict or set(row) != {"code", "moment_word", "fsum_word"}
                or row["code"] != (None if i == 0 else i-1)
                or (i and type(row["code"]) is not int)):
            raise ValueError("Exactly ordered full256 enumeration")
        moment, total = _word(row["moment_word"]), _word(row["fsum_word"])
        if moment <= 0 or total <= 0 or moment != total/8:
            raise ValueError("Saved positive fixed-eight moment reduction")
        moments.append(moment)
    selected = min(range(256), key=lambda c: (moments[c+1], c))
    if (type(result.get("chosen_code")) is not int or result["chosen_code"] != selected
            or data.get("selected_code") != selected
            or data.get("score_returns") != 257 or data.get("exp_terms") != 2056
            or data.get("fsum_returns") != 257
            or data.get("selection", {}).get("selected_code") != selected
            or data["selection"].get("chosen_score_index") != selected+1
            or data["selection"].get("incumbent_score_index") != 0
            or data["selection"].get("status") != "unadopted_proposal"
            or data["selection"].get("ideal_real_argmin_proved") is not False
            or result.get("exact_real_enum_argmin_claimed") is not False):
        raise ValueError("Saved F64 minimum/tie-break or proposal scope differs")
    primitive = result.get("enumeration_arithmetic", {})
    expected = plan["expected_arithmetic"]["endpoint" if selected in (0,255) else "interior"]
    if (primitive.get("arithmetic") != expected
            or primitive.get("active_primitive_request", "missing") is not None):
        raise ValueError("Actual completed enumeration arithmetic prefix required")
    exp, sums, inverse = (primitive.get("exp_return_prefix"), primitive.get("fsum_return_prefix"),
                          primitive.get("atanh_return_prefix"))
    if (type(exp) is not list or len(exp) != 2056 or type(sums) is not list or len(sums) != 257
            or type(inverse) is not list or len(inverse) != (0 if selected in (0,255) else 1)):
        raise ValueError("Every primitive actual return prefix required")
    acknowledged = primitive.get("primitive_return_captures")
    if (type(acknowledged) is not list or len(acknowledged) != 2313+len(inverse)
            or len(set(acknowledged)) != len(acknowledged)):
        raise ValueError("Every primitive return was retained before score validation")
    for i, row in enumerate(sums):
        tag={"kind":"incumbent" if i==0 else "constant","code":None if i==0 else i-1}
        terms=exp[8*i:8*i+8]
        if (row.get("ordinal")!=i or row.get("score")!=tag
                or row.get("inputs")!=[r["returned"] for r in terms]
                or Q.from_float(row["returned"])!=_word(rows[i]["fsum_word"])
                or any(r.get("ordinal")!=8*i+j or r.get("score")!=tag for j,r in enumerate(terms))):
            raise ValueError("Saved actual exp/fsum prefix grouping differs")
    return selected, expected

def pure_qualification_gate(result, plan):
    value=result.get("pure_qualification", {})
    original=value.get("original_matrix_result", {})
    names=plan["pure_qualification"]["case_names"]
    if (value.get("passed") is not True or not all(value.get("checks", {}).values())
            or value.get("actual_calls")!=plan["pure_qualification"]["calls"]
            or value.get("arithmetic")!=plan["pure_qualification"]["arithmetic"]
            or original.get("status")!="passed"
            or [r.get("name") for r in original.get("cases", [])]!=names
            or any(r.get("passed") is not True for r in original["cases"])
            or original.get("counts")!=plan["pure_qualification"]["original_counts"]
            or value.get("actual_score_returns")!=517 or value.get("actual_exp_returns")!=4136
            or value.get("actual_fsum_returns")!=517 or value.get("actual_expected_refusals")!=4
            or any(type(value.get(k)) is not int or value[k]!=0
                   for k in ("new_bank_reads","new_models","new_codecs","new_C_recovery"))):
        raise ValueError("Original seven-case pure phase did not fully pass before the pilot")
    return value["arithmetic"]

def prediction_matches(row):
    predicted=row["exact_prediction"]
    quality=row["candidate_quality"]["per_modality"]
    if type(quality) is not list or len(quality)!=4:
        raise ValueError("Four actual exact quality values")
    values=tuple(exact(x) for x in quality)
    gross=exact(row["candidate_gross"])
    fee=exact(row["candidate_fees"]["external_total_fee"])
    return (values[1]==exact(predicted["image_q"])
        and tuple(values[m] for m in (0,2,3))==tuple(exact(x) for x in predicted["other_q"])
        and gross==exact(predicted["joint"]) and fee==exact(predicted["fee"])
        and gross-fee==exact(predicted["net"]))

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
            or admission.get("role")!="constant_image792_train8_pilot"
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
    status=result.get("proposal_status")
    if status not in plan["expected_counts"]: raise ValueError("Declared one-shot solver outcome")
    selected_code, expected_arithmetic = enumeration_gate(result, plan)
    qualified_arithmetic = pure_qualification_gate(result, plan)
    expected_arithmetic = {**qualified_arithmetic, **expected_arithmetic}
    counts=result["actual_counts"];expected=plan["expected_counts"][status]
    if (counts.get("calls")!=expected or counts.get("logging_errors")!=[]
            or counts.get("open_call_ids")!=[] or counts.get("arithmetic")!=expected_arithmetic
            or counts.get("retained_by_role")!={k:v["returned"] for k,v in expected.items()}
            or counts.get("measured_after_complete_retention")!=plan["expected_measured"][status]
            or process.get("actual_counts")!=counts
            or result.get("counts",{}).get("passed") is not True
            or not all(result["counts"].get("checks",{}).values())):
        raise ValueError("Actual complete returned/retained paid call counts differ")
    p=result.get("original_C_provenance",{})
    if (p.get("split")!="train" or p.get("source_manifest")!=plan["C_source_manifest"]
            or p.get("gate",{}).get("binding_sha256")!=plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False or p.get("new_models")!=0
            or p.get("new_codec_calls")!=0 or p.get("new_initializers")!=0):
        raise ValueError("Actual original C provenance differs")
    comparison=result.get("initial_baseline_comparison",{})
    if comparison.get("passed") is not True or not all(comparison.get("checks",{}).values()):
        raise ValueError("Initial full8 original C comparison failed")
    if result.get("parameter_words")!=825327 or result.get("allowed_edit_words")!=17:
        raise ValueError("Complete-owner edit layout")
    for name in plan["zero_result_fields"]:
        if type(result.get(name)) is not int or result[name]!=0:
            raise ValueError("Forbidden work/result: "+name)
    if result.get("new_dynamic_or_generalization_claim") is not False:
        raise ValueError("Exposed static pilot scope required")
    decision=result["decision"]
    if status!="constant_candidate_materialized":
        raise ValueError("A complete selected constant candidate is required")
    if decision.get("invariants_passed") is not True or not all(decision.get("invariants",{}).values()):
        raise ValueError("Actual owner/output invariants failed")
    old=_word(decision["initial_ce_word"]);new=_word(decision["candidate_ce_word"])
    base=_word(decision["fixed_baseline_ce_word"])
    rows=decision.get("per_row")
    if type(rows) is not list or len(rows)!=8: raise ValueError("Full eight hard row reports")
    predictions=[prediction_matches(row) for row in rows]
    hits=[type(row["candidate_integer"]) is int and row["candidate_integer"]==selected_code for row in rows]
    if (decision.get("chosen_code")!=selected_code
            or any(row.get("chosen_code")!=selected_code or row.get("row")!=i
                   or row.get("bank_index")!=8+i or row.get("missing_from_observation") is not True
                   or row.get("exact_prediction_matches_actual") is not predictions[i]
                   or row.get("selected_integer_equals_chosen") is not hits[i]
                   for i,row in enumerate(rows))):
        raise ValueError("Full-eight actual code or exact prediction comparison differs")
    tests={"all_eight_selected_integers_equal_chosen":all(hits),
           "all_eight_exact_prediction_matches":all(predictions),
           "strict_complete_eight_ce_improvement":new-old>Q(1,10**12),
           "fixed_historical_ce_floor":new>=base}
    accepted=all(tests.values())
    if (decision.get("acceptance_tests")!=tests or decision.get("accepted") is not accepted
            or result["accepted"] is not accepted):
        raise ValueError("Actual complete-eight hard acceptance differs")
    selected=result["candidate_owner_identity"] if accepted else result["original_owner_identity"]
    if (result.get("selected_owner_identity")!=selected
            or result.get("original_owner_retained_on_rejection") is not (not result["accepted"])
            or result.get("outer_success_required_before_selected_owner_use") is not True):
        raise ValueError("Selected owner/fallback gate")
    readbacks=result.get("complete_major_readbacks")
    if (type(readbacks) is not list or not readbacks
            or len({r["capture"] for r in readbacks})!=len(readbacks)
            or result.get("selected_owner_capture") not in {r["capture"] for r in readbacks}):
        raise ValueError("Complete selected owner and major returns were not read back")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
            "science_file_manifest":mf,"selected_owner_identity":selected,
            "accepted":result["accepted"],"archive_sha_and_eof_crc_rechecked":True,
            "scope":"Complete retained metadata/archive gate, not a new model or payload replay"}
