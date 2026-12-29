"""Complete source/prior-outcome identity admission without scientific recomputation."""
import json
from pathlib import Path
import re
from outer_support import checked_manifest,record


def hex_id(value,n):
    if type(value) is not str or re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is None:
        raise ValueError("Complete lowercase immutable identity required")
    return value


def exact_manifest(root,name,expected):
    root=Path(root).resolve()
    hex_id(expected,64)
    members=checked_manifest(root,name,expected)
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual!=set(members)|{name}:raise ValueError("Complete original/source membership differs")
    return members


def admit_qualification(root,expected,current,source_root,store):
    root=Path(root).resolve();source_root=Path(source_root).resolve()
    files=exact_manifest(root,"FILE_MANIFEST.json",expected)
    controls={}
    for name in ("EXECUTION.json","OUTER_ADMISSION.json","science/PROCESS.json",
                 "science/ADMISSION.json","science/FILE_MANIFEST.json","science/data/RESULT.json"):
        if name not in files:raise ValueError("Missing qualification control")
        controls[name]=json.loads((root/name).read_bytes())
    store.save("QUALIFICATION_CONTROLS_BEFORE_ASSERT.json",{"expected_manifest":expected,"controls":controls})
    execution=controls["EXECUTION.json"];outer=controls["OUTER_ADMISSION.json"]
    process=controls["science/PROCESS.json"];admission=controls["science/ADMISSION.json"]
    sm=controls["science/FILE_MANIFEST.json"];result=controls["science/data/RESULT.json"]
    if (execution.get("child_returncode")!=0 or execution.get("child_terminal") is not True
            or execution.get("science_passed") is not True or execution.get("timed_out") is not False
            or execution.get("error") is not None or process.get("status")!="PASSED"
            or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
            or sm.get("finalization_errors")!=[] or (root/"science/FAILURE.json").exists()
            or json.loads((root/"FILE_MANIFEST.json").read_bytes()).get("inventory_errors")!=[]):
        raise ValueError("Complete successful qualification termination/retention required")
    science_sha=record(root/"science/FILE_MANIFEST.json")["sha256"]
    if execution.get("science_manifest",{}).get("sha256")!=science_sha:
        raise ValueError("Actual child manifest identity differs")
    exact_manifest(root/"science","FILE_MANIFEST.json",science_sha)
    source_files=exact_manifest(root/"source","SOURCE_MANIFEST.json",current["source_manifest"])
    if (source_files!=current["source_files"] or
            (root/"source/SOURCE_MANIFEST.json").read_bytes()!=(source_root/"SOURCE_MANIFEST.json").read_bytes()):
        raise ValueError("Original qualification's complete source differs")
    for name in source_files:
        if (root/"source"/name).read_bytes()!=(source_root/name).read_bytes():
            raise ValueError("Original qualification source bytes differ: "+name)
    protocol=json.loads((source_root/"PROTOCOL.json").read_bytes())
    expected_limits=protocol["roles"]["qualify"]["child_limits"]
    for key in ("source_manifest","published_commit","runtime","thread_variables"):
        if admission.get(key)!=current[key]:raise ValueError("Qualification source/runtime differs: "+key)
    if (admission.get("role")!="qualify" or admission.get("requested_limits")!=expected_limits
            or admission.get("actual_limits")!=expected_limits or len(admission.get("affinity",[]))!=1
            or outer.get("published_commit")!=current["published_commit"]
            or outer.get("source_manifest")!=current["source_manifest"]):
        raise ValueError("Qualification environment/resource/outer identity differs")
    if (result.get("passed") is not True or result.get("role")!="qualify"
            or result.get("fixed_cases")!=36 or result.get("positive_semantic_cases")!=21
            or result.get("refusal_cases")!=15
            or result.get("passed_names")!=protocol["qualification"]["case_names"]
            or result.get("source_manifest")!=current["source_manifest"]
            or result.get("published_commit")!=current["published_commit"]
            or any(result.get(k)!=0 for k in ("new_coefficient_calls","new_model_calls",
                    "new_terminal_oracle_calls","old_input_archive_reads","new_data","new_parameter_updates"))):
        raise ValueError("The fixed complete pure qualification is required")
    store.event("qualification_admitted",manifest=expected,
                actual_host_exit0_and_archive_still_require_independent_parent_readback=True)
    return {"manifest_sha256":expected,"source_files":source_files,"controls":controls}
