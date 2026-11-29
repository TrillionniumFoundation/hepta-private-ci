"""Consistency of the original owned-host terminal evidence, never host authentication."""
import hashlib
import io
import math
import zipfile
from cell_admission import FILE_CAP, checked_json

FIELDS = ("request_sha256","study_protocol_sha256","profile_sha256",
          "launcher_source_sha256","entry_source_sha256")
ARTIFACTS = ("RESULTS.zip","SUMMARY.json","JOB_RECEIPT.json","ATTEMPT_LEDGER.json")


def expected_launch(protocol, protocol_sha256, bound_profile, request_sha256):
    profile=protocol["execution_profile"]
    return dict(request_sha256=request_sha256,study_protocol_sha256=protocol_sha256,
        profile_sha256=profile["profile_sha256"],launcher_source_sha256=profile["launcher_source_sha256"],
        entry_source_sha256=profile["entry_source_sha256"],
        boot_id_sha256=bound_profile["boot_id_sha256"],limits=profile["limits"])


def bind_owned(launch_raw, launch_sha, final_raw, final_sha, archive_raw, summary_raw,
               expected, previous):
    if len(launch_raw)>65536 or len(final_raw)>65536 or len(summary_raw)>65536:
        raise ValueError("bounded original owned terminal records required")
    launch,final=checked_json(launch_raw,launch_sha),checked_json(final_raw,final_sha)
    if (launch.get("schema")!="hepta-fixed-b-owned-launch-v1"
            or final.get("schema")!="hepta-fixed-b-owned-final-v1"
            or type(launch.get("job_index")) is not int or launch["job_index"]!=1
            or type(final.get("job_index")) is not int or final["job_index"]!=1
            or final.get("launch_sha256")!=launch_sha
            or final.get("request_sha256")!=expected["request_sha256"]):
        raise ValueError("original owned job1 identity differs")
    if any(launch.get(key)!=expected[key] for key in FIELDS):
        raise ValueError("original launch source/study/profile identity differs")
    boot=launch.get("boot_id")
    if (type(boot) is not str or hashlib.sha256(boot.encode()).hexdigest()!=expected["boot_id_sha256"]
            or launch.get("limits")!=expected["limits"]):
        raise ValueError("original owned host or limits changed")
    if (final.get("terminal")!="SUCCEEDED" or type(final.get("child_exit_code")) is not int
            or final["child_exit_code"]!=0 or final.get("child_signal") is not None
            or final.get("child_reaped") is not True or final.get("cleanup_certain") is not True
            or final.get("process_group_terminated") is not True
            or final.get("scientific_cost_complete") is not True):
        raise ValueError("original owned terminal is not confirmed successful and reaped")
    for name,cap in (("scientific_cpu_seconds",480),("scientific_wall_seconds",540)):
        value=final.get(name)
        if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=cap:
            raise ValueError("original externally observed whole-science cost did not qualify")
    actual=dict(zip(ARTIFACTS,(archive_raw,summary_raw,
        previous["receipt_bytes"],previous["ledger_bytes"])))
    for name,raw in actual.items():
        pin=final["scientific_artifacts"][name]
        if (len(raw)>FILE_CAP or type(pin["bytes"]) is not int or pin["bytes"]!=len(raw)
                or pin["sha256"]!=hashlib.sha256(raw).hexdigest()):
            raise ValueError("actual complete collected artifact differs: "+name)
    summary=checked_json(summary_raw,final["scientific_artifacts"]["SUMMARY.json"]["sha256"])
    if (summary.get("scientific_completion")!="NORMAL_COMPLETION"
            or summary.get("qualified_before_summary_write") is not True
            or summary.get("cleanup_qualified") is not True
            or summary.get("packaging_error") is not None):
        raise ValueError("scientific close snapshot failed; external success cannot replace it")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        if len(archive.namelist())!=len(set(archive.namelist())):
            raise ValueError("duplicate whole-results archive members")
        for name in ("JOB_RECEIPT.json","ATTEMPT_LEDGER.json"):
            with archive.open(name) as stream:raw=stream.read(FILE_CAP+1)
            if raw!=actual[name]:
                raise ValueError("original scientific records differ from actual ZIP members")
    return dict(kind="rog_owned_cpu",original_launch_sha256=launch_sha,
        original_final_sha256=final_sha,original_request_sha256=expected["request_sha256"],
        original_results_zip_sha256=final["scientific_artifacts"]["RESULTS.zip"]["sha256"],
        scientific_cpu_seconds=final["scientific_cpu_seconds"],
        scientific_wall_seconds=final["scientific_wall_seconds"],
        local_check_scope="Byte and schema consistency only. The sole owner must independently recover the original h launch/terminal and artifacts by the same authenticated identity. These JSON objects are not a host or provider signature.")
