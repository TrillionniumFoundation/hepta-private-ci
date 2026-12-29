"""Pinned old evidence is inherited explicitly; the new frame logger has its own gate."""
import json
from pathlib import Path
from gt_identity import manifest
from gt_retained import identity
from gt_v3_gate import serialization_qualified,new_assembly
from gt_frame_format import environment_identity

CODEC_CASES=("roundtrip_events_artifacts","independent_repeated_records","raw_fallback",
    "global_channel_order","truncated_header","truncated_payload","corrupted_payload",
    "oversized_declaration","bounded_decompression","logical_role_refusal",
    "logical_channel_refusal","physical_role_refusal","physical_channel_refusal",
    "partial_write_completion","zero_write_tail","raised_write_tail",
    "independent_close_failures","outside_work_refusal","duplicate_artifact","immutable_original",
    "raw_record_refusal","frame_count_refusal")


def _json(path):
    return json.loads(Path(path).read_bytes())


def _prior_outer(root,role,pin,source_root,runtime):
    root=Path(root).resolve();wanted=pin[role]
    files=manifest(root,"FILE_MANIFEST.json",wanted["outer_manifest"],exact=True)
    fm=_json(root/"FILE_MANIFEST.json")
    execution=_json(root/"EXECUTION.json")
    outer=_json(root/"OUTER_ADMISSION.json")
    child=_json(root/"science/ADMISSION.json")
    process=_json(root/"science/PROCESS.json")
    inner=_json(root/"science/FILE_MANIFEST.json")
    manifest(root/"science","FILE_MANIFEST.json",wanted["science_manifest"],exact=True)
    sf=manifest(root/"source","SOURCE_MANIFEST.json",pin["source_manifest"],exact=True)
    ef=manifest(root/"executor","EXECUTOR_MANIFEST.json",pin["executor_manifest"],exact=True)
    if ((root/"source/SOURCE_MANIFEST.json").read_bytes()
            !=(source_root/pin["source_manifest_original"]).read_bytes()
            or (root/"executor/EXECUTOR_MANIFEST.json").read_bytes()
            !=(source_root/pin["executor_manifest_original"]).read_bytes()
            or sf!=pin["old_source_file_map"]):
        raise ValueError("Pinned original complete v3 source/executor manifest differs")
    if (fm.get("inventory_errors")!=[] or inner.get("finalization_errors")!=[]
            or identity((root/"EXECUTION.json").read_bytes())["sha256"]!=wanted["execution_sha256"]
            or execution.get("role")!=role or execution.get("child_started") is not True
            or execution.get("child_terminal") is not True or execution.get("child_returncode")!=0
            or execution.get("science_passed") is not True or execution.get("error") is not None
            or execution.get("timed_out") is not False or execution.get("automatic_retry") is not False
            or execution.get("science_manifest",{}).get("sha256")!=wanted["science_manifest"]
            or outer.get("source_commit")!=pin["source_commit"]
            or outer.get("source_manifest")!=pin["source_manifest"]
            or outer.get("executor_manifest")!=pin["executor_manifest"]
            or outer.get("role")!=role or outer.get("source_snapshot_checked") is not True
            or child.get("role")!=role or child.get("source_commit")!=pin["source_commit"]
            or child.get("source_manifest")!=pin["source_manifest"] or child.get("source_files")!=sf
            or child.get("environment")!=runtime
            or child.get("actual_limits")!=pin["old_roles"][role]["child_limits"]
            or child.get("requested_limits")!=pin["old_roles"][role]["child_limits"]
            or len(child.get("affinity",[]))!=1
            or process.get("status")!="PASSED" or process.get("failure_type") is not None
            or process.get("finalization_errors")!=[]
            or any((root/n).exists() for n in ("OUTER_FAILURE.json","science/FAILURE.json",
                                             "science/FINALIZATION_ERRORS.json"))):
        raise ValueError("Complete pinned old gate execution/control differs")
    return {"outer_manifest":wanted["outer_manifest"],"science_manifest":wanted["science_manifest"],
        "outer_payloads":len(files),"source_members":len(sf),"executor_members":len(ef),
        "checked_inner_and_outer_control_records":True,
        "authoritative_h_job_exit_remains_separately_reviewed":True}


def inherited_v3(serialization_root,assembly_root,source_root,runtime):
    source_root=Path(source_root).resolve();pin=_json(source_root/"INHERITED_V3.json")
    for name,wanted in pin["unchanged_members"].items():
        if identity((source_root/name).read_bytes())!=wanted:
            raise ValueError("An inherited numerical/report module changed: "+name)
    serial=_prior_outer(serialization_root,"serialization",pin,source_root,runtime)
    assembly=_prior_outer(assembly_root,"assembly",pin,source_root,runtime)
    sq=serialization_qualified(Path(serialization_root)/"science",pin["serialization"]["science_manifest"],
        pin["source_manifest"],pin["source_commit"],runtime,pin["io_manifest"])
    aq=new_assembly(Path(assembly_root)/"science",pin["assembly"]["science_manifest"],
        pin["source_manifest"],pin["source_commit"],runtime,pin["io_manifest"],
        pin["serialization"]["science_manifest"])
    return {"prior_source_commit":pin["source_commit"],"prior_source_manifest":pin["source_manifest"],
        "serialization":serial,"assembly":assembly,"unchanged_members":pin["unchanged_members"],
        "prior_cases":sq["result"]["fixed_cases"],
        "prior_columns":aq["result"]["qp"]["work_counts"]["columns_completed"],
        "new_previous_qualification_replays":0,"new_previous_QP_solves":0,
        "old_logger_evidence_is_not_current_codec_qualification":True}


def codec_qualified(root,expected,source_sha,commit,runtime,source_root):
    root=Path(root).resolve();manifest(root,"FILE_MANIFEST.json",expected,exact=True)
    value=_json(root/"data/RESULT.json");process=_json(root/"PROCESS.json")
    admission=_json(root/"ADMISSION.json");fm=_json(root/"FILE_MANIFEST.json")
    current=_json(Path(source_root)/"SOURCE_MANIFEST.json")["files"]
    policy=_json(Path(source_root)/"PROTOCOL.json")["roles"]["codec"]
    if (value.get("passed") is not True or value.get("role")!="codec"
            or value.get("source_manifest")!=source_sha or value.get("source_commit")!=commit
            or value.get("fixed_cases")!=len(CODEC_CASES) or value.get("passed_names")!=list(CODEC_CASES)
            or value.get("environment")!=runtime or admission.get("environment")!=runtime
            or admission.get("source_manifest")!=source_sha or admission.get("source_commit")!=commit
            or admission.get("source_files")!=current or admission.get("role")!="codec"
            or admission.get("actual_limits")!=policy["child_limits"]
            or admission.get("requested_limits")!=policy["child_limits"]
            or len(admission.get("affinity",[]))!=1
            or value.get("codec_environment")!=environment_identity()
            or admission.get("codec_environment")!=value.get("codec_environment")
            or any(value.get(k)!=0 for k in ("new_QP_solves","new_model_calls","old_input_reads",
                                             "new_parameter_updates","old_qualification_replays"))
            or process.get("status")!="PASSED" or process.get("failure_type") is not None
            or process.get("finalization_errors")!=[] or fm.get("finalization_errors")!=[]
            or (root/"FAILURE.json").exists() or (root/"FINALIZATION_ERRORS.json").exists()):
        raise ValueError("Current-source successful complete codec/IO qualification is required")
    return {"science_manifest":expected,"result":value,
        "authoritative_outer_actual_exit_zero_remains_required":True}
