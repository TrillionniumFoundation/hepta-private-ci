"""Stdlib-only completion gate for the fixed actual online-prefix qualification."""
from fractions import Fraction as Q
import json
from pathlib import Path
import zipfile
import n4_fraction
from outer_support import record,checked_manifest,stream_record

def _json(path):
    info=record(path)
    if info["bytes"]>16<<20: raise ValueError("Bounded retained result metadata")
    return json.loads(Path(path).read_bytes())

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

def verify(root,plan,commit):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    members=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=_json(science/"FILE_MANIFEST.json")
    result=_json(science/"RESULT.json");process=_json(science/"PROCESS.json")
    admission=_json(science/"ADMISSION.json");receipt=_json(root/"science.RECEIPT.json")
    before=_json(science/"ENVIRONMENT_BEFORE.json");after=_json(science/"ENVIRONMENT_AFTER.json")
    source_after=_json(science/"SOURCE_AFTER.json")
    actualfiles={str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}
    if actualfiles!=set(members)|{"FILE_MANIFEST.json"} or manifest.get("inventory_errors")!=[]:
        raise ValueError("Complete actual science membership")
    if any((science/name).exists() for name in ("FAILURE.json","records/STORAGE_FAILURE.json")):
        raise ValueError("A failed prefix cannot be admitted")
    if (result.get("passed") is not True or result.get("source_manifest")!=plan["source_manifest"]
            or result.get("published_commit")!=commit or result.get("schema")!=plan["result_schema"]
            or result.get("bank_index")!=8 or result.get("fresh_reference_nodes")!={"static":1,"dynamic":21}
            or result.get("no_N8_head_word_equality_claim") is not True):
        raise ValueError("Complete fixed same-N1 qualification/source required")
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
            or admission.get("role")!="online_prefix_qualification" or admission.get("N")!=1
            or admission.get("bank_index")!=8 or admission.get("new_bank_or_target_access") is not False
            or admission.get("source_manifest")!=plan["source_manifest"]
            or admission.get("published_commit")!=commit
            or admission.get("C_binding")!=plan["binding_file"]
            or admission.get("C_binding_canonical_sha256")!=plan["binding_canonical_sha256"]
            or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
            or admission["limits"].get("requested_limits")!=policy["child_limits"]
            or len(admission["limits"].get("affinity_after",[]))!=1
            or source_after.get("unchanged") is not True
            or source_after.get("files")!=admission.get("source_files")):
        raise ValueError("Actual fixed source/input/limits admission differs")
    if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
            or after.get("runtime_job_id")!=before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process",{}).get("affinity",[]))!=1
            or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
            or before["process"].get("nice")!=15 or after.get("process",{}).get("nice")!=15
            or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Same-process environment continuity")
    if result.get("setup_actual")!=plan["expected_setup"] or process.get("setup_actual")!=plan["expected_setup"]:
        raise ValueError("Single actual original recovery and qualification required")
    actual=result["actual_counts"];expected=plan["expected_calls"]
    if (actual.get("calls")!=expected or actual.get("logging_errors")!=[]
            or actual.get("open_call_ids")!=[] or actual.get("arithmetic")!={}
            or actual.get("retained_by_role")!={k:v["returned"] for k,v in expected.items() if v["returned"]}
            or actual.get("actor_modes_after_complete_retention")!=plan["expected_actor_modes"]
            or process.get("actual_counts")!=actual
            or result.get("counts",{}).get("passed") is not True
            or not result["counts"].get("checks") or not all(result["counts"]["checks"].values())
            or result["counts"].get("actual_returned_totals")!=plan["expected_totals"]):
        raise ValueError("Observed actual/retained counts differ")
    provenance=result.get("original_C_provenance",{});gate=provenance.get("gate",{})
    if (provenance.get("split")!="train" or provenance.get("source_manifest")!=plan["C_source_manifest"]
            or gate.get("binding_sha256")!=plan["binding_canonical_sha256"]
            or gate.get("all_47_original_cases_passed") is not True
            or provenance.get("targets_recovered") is not False or provenance.get("new_models")!=0
            or provenance.get("new_codec_calls")!=0 or provenance.get("new_initializers")!=0
            or result.get("owner_identity")!=provenance.get("owner_identity")
            or result.get("kernel_identity")!=provenance.get("kernel_source_id")
            or result.get("input_identity")!=provenance.get("observation_identity")):
        raise ValueError("Original C retained-only provenance differs")
    for name in plan["zero_result_fields"]:
        if type(result.get(name)) is not int or result[name]!=0:raise ValueError("Forbidden work "+name)
    groups=result.get("control_groups")
    if (type(groups) is not list or [g.get("name") for g in groups]!=plan["control_group_names"]
            or any(g.get("passed") is not True for g in groups)
            or [g.get("cases") for g in groups]!=[4,3,2,4,7,4]
            or [g.get("rejections") for g in groups]!=[0,0,0,4,7,4]):
        raise ValueError("All fixed CDF/real-entry groups must pass")
    comparisons=result.get("comparisons");requests=result.get("requests")
    if type(comparisons) is not list or type(requests) is not list or len(comparisons)!=22 or len(requests)!=22:
        raise ValueError("All twenty-two original comparisons required")
    visible=None;unit_sum=0
    for wanted,c,r in zip(plan["expected_requests"],comparisons,requests):
        if (c.get("path")!=wanted["path"] or c.get("static") is not wanted["static"]
                or r.get("case")!=wanted["case"] or r.get("history")!=wanted["path"]
                or r.get("static") is not wanted["static"]
                or r.get("used_uniforms")!=wanted["draws"]
                or c.get("passed") is not True or not c.get("flags") or not all(c["flags"].values())):
            raise ValueError("A prefix selection/reference scope differs")
        words=c.get("word_comparisons")
        if (type(words) is not list or not words
                or any(w.get("exact") is not True or w.get("actual_shape")!=w.get("expected_shape")
                       or w.get("actual_dtype")!=w.get("expected_dtype")
                       or w.get("actual_c_sha256")!=w.get("expected_c_sha256") for w in words)
                or c.get("compared_words")!=sum(w["words"] for w in words)):
            raise ValueError("All retained numeric words must match exactly")
        payloads=c.get("hard_payloads")
        if (type(payloads) is not list or [r.get("mode") for r in payloads]!=list(range(4))
                or any(r.get("exact") is not True or r.get("actual_bytes")!=r.get("expected_bytes")
                       or r.get("actual_sha256")!=r.get("expected_sha256") for r in payloads)):
            raise ValueError("Four complete original hard payloads must match")
        cost=r["declared_cost"];depth=len(wanted["path"]);units=15 if wanted["static"] else 16+18*depth
        samples=cost["visible_sample_count"]
        if type(samples) is not int or samples<0 or (visible is not None and visible!=samples):
            raise ValueError("Same observed-copy tariff inputs")
        visible=samples;unit_sum+=units
        if (cost["declared_path_units"]!=units or cost["depth"]!=depth or cost["static"] is not wanted["static"]
                or cost["actual_qvi_ticks"]!=16*depth or cost["terminal_head_examples"]!=4
                or n4_fraction.decode(cost["path_fee"])!=Q(units,2000)
                or n4_fraction.decode(cost["setup_fee"])!=Q(1,1024)
                or n4_fraction.decode(cost["visible_copy_fee"])!=Q(samples,2**24)
                or n4_fraction.decode(cost["total_fee"])!=Q(units,2000)+Q(1,1024)+Q(samples,2**24)):
            raise ValueError("Declared per-request costs must retain the original fee law")
    if unit_sum!=999:raise ValueError("Online request tariff total differs")
    readbacks=result.get("complete_major_readbacks")
    if (type(readbacks) is not list or not readbacks
            or len({r["capture"] for r in readbacks})!=len(readbacks)
            or result.get("schedule_capture") not in {r["capture"] for r in readbacks}
            or any(r["capture"] not in {row["capture"] for row in readbacks} for r in requests)):
        raise ValueError("Reference/schedule/complete inference returns were not read back")
    refs=result.get("reference_captures")
    if (type(refs) is not dict or set(refs)!={"static15","dynamic_cap52"}
            or any(type(row) is not dict or set(row)!={"tree","emissions"} for row in refs.values())):
        raise ValueError("Both actual reference returns must be explicitly identified")
    reference_names=[name for row in refs.values() for name in row.values()]
    if (len(set(reference_names))!=4
            or any(name not in {row["capture"] for row in readbacks} for name in reference_names)):
        raise ValueError("All four complete N=1 reference returns must be read back")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
        "science_file_manifest":mf,"archive_sha_and_eof_crc_rechecked":True,
        "exact_N1_comparisons":22,"online_request_declared_unit_sum":unit_sum,
        "scope":"Complete original metadata/archive gate; no new model, codec, RNG or quality replay."}
