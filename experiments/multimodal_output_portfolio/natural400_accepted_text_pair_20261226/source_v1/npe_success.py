"""Stdlib-only complete paired-evaluation gate; negative dynamic gain is valid."""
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
            or result.get("evaluation_complete_is_not_positive_gain") is not True
            or result.get("automatic_deployment") is not False):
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
            or admission.get("role")!="accepted_text_same_owner_static8_dynamic8"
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
        raise ValueError("One restoration and one fixed paired evaluation")
    counts=result["actual_counts"];expected=plan["expected_calls"]
    if (counts.get("calls")!=expected or counts.get("retained_by_role")!={k:v["returned"] for k,v in expected.items()}
            or counts.get("logging_errors")!=[] or counts.get("open_call_ids")!=[]
            or counts.get("arithmetic")!={} or counts.get("measured_after_complete_retention")!=plan["expected_measured"]
            or process.get("actual_counts")!=counts or result.get("counts",{}).get("passed") is not True
            or not result["counts"].get("checks") or not all(result["counts"]["checks"].values())
            or result["counts"]["actual"]["calls"]!=expected
            or result["counts"]["expected_calls"]!=expected):
        raise ValueError("Complete actual operators, measured examples and return acknowledgements")
    if (result.get("evaluated_owner_identity")!=plan["selected_owner"]
            or result.get("evaluated_parameters")!=plan["selected_parameters"]
            or result.get("parameter_words")!=825327
            or result.get("original_C_owner_identity")!=plan["original_C_owner"]):
        raise ValueError("One immutable accepted owner and separate original C")
    for key in plan["zero_result_fields"]:
        if type(result.get(key)) is not int or result[key]!=0:
            raise ValueError("Unexpected work: "+key)
    gate=result.get("selected_input_gate")
    if (gate!=_json(science/"SELECTED_INPUT_RETURNED.json")
            or gate.get("binding_sha256")!=plan["selected_binding_canonical_sha256"]
            or gate.get("source_commit")!=plan["selected_source_commit"]
            or gate.get("source_manifest")!=plan["selected_source_manifest"]
            or gate.get("selected_owner")!=plan["selected_owner"]):
        raise ValueError("Successful selected-original admission")
    p=result.get("original_C_provenance",{})
    if (p.get("split")!="train" or p.get("source_manifest")!=plan["C_source_manifest"]
            or p.get("gate",{}).get("binding_sha256")!=plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False or p.get("new_models")!=0
            or p.get("new_codec_calls")!=0 or p.get("new_initializers")!=0):
        raise ValueError("Original C recovery contract")
    target_order=result["target_order"]
    if (target_order.get("all_new_generations_before_target_read") is not True
            or target_order.get("target_reads")!=0 or target_order.get("target_events")!=[]):
        raise ValueError("Both actual generations precede new train targets")
    c=result["comparison"];words=c["words"]
    if (c.get("passed") is not True or not c.get("checks") or not all(c["checks"].values())
            or c.get("fixed_same_owner")!=plan["selected_owner"]
            or c.get("no_deployment_selection") is not True
            or c.get("new_interval_or_true_population_claim") is not False
            or exact(c["static_tolerance_exact"])!=Q(1,10**12)):
        raise ValueError("Actual paired comparison and unchanged tolerance")
    values={k:_word(v) for k,v in words.items()}
    wanted={
        "dynamic_CE_minus_same_owner_static":values["new_dynamic_CE"]-values["new_static_CE"],
        "dynamic_NDU_minus_same_owner_static":values["new_dynamic_NDU"]-values["new_static_NDU"],
        "static_CE_minus_historical_B":values["new_static_CE"]-values["historical_C_CE"],
        "dynamic_CE_minus_historical_B":values["new_dynamic_CE"]-values["historical_C_CE"]}
    if ({k:exact(v) for k,v in c["differences"].items()}!=wanted
            or c.get("dynamic_at_least_historical_B") is not (wanted["dynamic_CE_minus_historical_B"]>=0)
            or c.get("dynamic_CE_above_same_owner_static") is not (wanted["dynamic_CE_minus_same_owner_static"]>0)
            or c.get("dynamic_NDU_above_same_owner_static") is not (wanted["dynamic_NDU_minus_same_owner_static"]>0)
            or _raw(words["historical_C_CE"])!=_raw(plan["historical_B_word"])
            or _raw(result["fixed_historical_B_word"])!=_raw(plan["historical_B_word"])
            or _raw(words["original_accepted_static_CE"])!=_raw(plan["accepted_static_CE_word"])
            or _raw(words["original_accepted_static_NDU"])!=_raw(plan["accepted_static_NDU_word"])
            or abs(values["new_static_CE"]-values["original_accepted_static_CE"])>Q(1,10**12)
            or abs(values["new_static_NDU"]-values["original_accepted_static_NDU"])>Q(1,10**12)):
        raise ValueError("Reported-word differences or original static reproduction differ")
    captures=[]
    for key,nodes,c0,ticks,cap in (("static",1,0,0,15),("dynamic",21,80,2560,52)):
        s=result[key];metrics=s["metrics"]
        if (s.get("owner_identity")!=plan["selected_owner"] or s.get("mode")!=key
                or len(s.get("paths",[]))!=nodes or metrics.get("nodes_per_context")!=nodes
                or metrics.get("context_count")!=8 or metrics.get("c0_scalar_forward_calls")!=c0
                or metrics.get("maximum_path_units")!=cap
                or s["actual_forward_ledger"]["qvi_tick_examples"]!=ticks
                or _raw(s["external_CE_word"])!=_raw(words["new_"+key+"_CE"])
                or _raw(s["recursive_NDU_word"])!=_raw(words["new_"+key+"_NDU"])):
            raise ValueError("Full actual mode/owner/physical objective scope")
        paths=[row["history"] for row in s["paths"]]
        expected_paths=[[]]
        if key=="dynamic":
            expected_paths += [[[a,sign]] for a in (1,2) for sign in (-1,1)]
            expected_paths += [[[a,sign],[b,t]] for a in (1,2) for sign in (-1,1)
                              for b in (1,2) for t in (-1,1)]
        if paths!=expected_paths:
            raise ValueError("Complete canonical path order")
        for path in s["paths"]:
            if len(path["rows"])!=8:raise ValueError("All eight hard rows per terminal history")
            depth=len(path["history"]);tariff=15 if key=="static" else 16+18*depth
            for i,row in enumerate(path["rows"]):
                quality=tuple(exact(x) for x in row["quality"]["per_modality"])
                gross=exact(row["gross"]);fee=row["fees"]
                if (row["row"]!=i or row["bank_index"]!=i+8 or len(quality)!=4
                        or sum(quality,Q())/8+min(quality)/2!=gross
                        or gross-exact(fee["external_total_fee"])!=exact(row["net"])
                        or fee["abstract_path_units"]!=tariff or fee["mode"]!=key
                        or len(row["payloads"])!=4):
                    raise ValueError("Exact all-modality hard quality and complete tariff")
        captures.extend(s["captures"].values())
    if (result["static"]["input_identity"]!=result["dynamic"]["input_identity"]
            or result["static"]["kernel_identity"]!=result["dynamic"]["kernel_identity"]):
        raise ValueError("Same input/kernel between paid modes")
    path=science/"COMPLETE_READBACKS.json"
    if record(path)!=result.get("complete_readbacks"):raise ValueError("Complete readback index identity")
    readbacks=_json(path);names=[v["capture"] for v in readbacks]
    if (len(names)!=result.get("major_readback_count") or len(set(names))!=len(names)
            or any(n not in names for n in captures+[result["evaluated_owner_capture"]])
            or any(not target_order[k] in names for k in ("static_tree_capture","static_emission_capture",
                "dynamic_tree_capture","dynamic_emission_capture"))):
        raise ValueError("Full actual tree/head/score/objective/owner readback")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
        "science_file_manifest":mf,"evaluated_owner_identity":plan["selected_owner"],
        "archive_sha_and_eof_crc_rechecked":True,
        "scope":"Complete fixed-owner evaluation; no positive-gain requirement or deployment choice"}
