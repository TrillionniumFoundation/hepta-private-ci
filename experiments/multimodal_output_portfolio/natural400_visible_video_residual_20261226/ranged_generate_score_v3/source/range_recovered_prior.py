"""Keep the failed encoder and its successful read-only audit distinct."""
from pathlib import Path
import re
from fresh_io import parse
from range_stage_common import need, identity, member_map, path_root, tool_value
from range_stage_archive import file_identity

OLD_COUNTS={"processor":30,"model_forward":30,"pooling":29}

def failed_normal(fixed,reader):
    sr=reader.absolute(fixed["normal"]["status"],"old_encoder_STATUS.json")
    lr=reader.absolute(fixed["normal"]["logs"],"old_encoder_LOGS.json")
    status,logs=tool_value(sr),tool_value(lr)
    need(status.get("job_id")==logs.get("job_id")==fixed["normal_job"]
         and status.get("state")=="failed" and type(status.get("exit_code")) is int
         and status["exit_code"]==1 and status.get("timed_out") is False
         and status.get("cancelled") is False and status.get("automatic_retry") is False
         and status.get("output_complete") is True and status.get("output_durable") is True
         and status.get("terminal_publication_confirmed") is True,"Original FAILED normal terminal")
    streams={}
    for name in ("stdout","stderr"):
        row=logs[name]
        need(row.get("offset")==0 and row.get("eof") is True
             and type(row.get("bytes_hex")) is str
             and re.fullmatch(r"(?:[0-9a-f]{2})*",row["bytes_hex"]) is not None,"Complete original stream")
        raw=bytes.fromhex(row["bytes_hex"])
        need(len(raw)==row["next_offset"]==row["size"]<=1048576 and raw.decode("utf8")==row["text"]
             and status["log_bytes"][name]=={"seen":len(raw),"stored":len(raw)}
             and status["log_synced"][name] is True and status["log_truncated"][name] is False
             and status["log_errors"][name] is None,"No missing failed-producer log bytes")
        streams[name]=identity(raw)
    return {"job_id":fixed["normal_job"],"exit_code":1,"status":identity(sr),"logs":identity(lr),"streams":streams}

def admit_prior(source,reader,output):
    fixed=parse(source["ENCODER_FAILED_PRIOR_FIXED.json"])
    need(fixed.get("schema")=="natural400.encoder-prefix-recovery.prior-fixed.v1"
         and fixed.get("previous_failure_relabelled") is False,"Fixed failed predecessor")
    root=path_root(fixed["output"])
    controls={}
    for name,record in sorted(fixed["controls"].items()):
        need(record["path"]==str(root/name),"Pinned old control path")
        controls[name]=parse(reader.absolute(record,"failed_"+name))
    original_normal=failed_normal(fixed,reader)
    failure,process,receipt=(controls[n] for n in ("FAILURE.json","PROCESS.json","RECEIPT.json"))
    need(failure.get("type")=="RuntimeError"
         and failure.get("message")=="Before-next-operation resource boundary"
         and process.get("status")==receipt.get("status")=="FAILED"
         and process.get("finalization_errors")==[]
         and receipt.get("finalization_errors")==[{"message":"Phase did not finish successfully",
             "stage":"phase_finalization","type":"RuntimeError"}]
         and receipt.get("normal_job_before")==receipt.get("normal_job_after")==fixed["normal_job"]
         and receipt.get("target_reads")==0 and receipt.get("automatic_retry") is False
         and controls["SOURCE_AFTER.json"].get("same") is True,"Keep the actual cooperative failure")
    need(receipt["original_archive"]==fixed["archive"]
         and receipt["actual_source_commit"]==fixed["source_commit"]
         and receipt["source_manifest_sha256"]==fixed["source_manifest_sha256"],"Old source/job/archive")
    members=member_map(controls["FULL_PREFIX_MANIFEST.json"])
    need(len(members)+1==360 and members.get("returns/RETURNS.frames")==fixed["frames"],
         "Original complete prefix inventory")
    for name,record in fixed["controls"].items():
        if name not in ("FULL_PREFIX_MANIFEST.json","RECEIPT.json"):
            need(members.get(name)=={k:record[k] for k in ("bytes","sha256")},"Old control membership")
    output.check()
    archive=file_identity(fixed["archive"]["path"],96*1024**2)
    output.json("OLD_ENCODER_ARCHIVE_IDENTITY.json",archive)
    need(archive=={k:fixed["archive"][k] for k in ("bytes","sha256")},"Entire preserved failed archive")
    launches={}
    for record in fixed["original_launch"]:
        name=Path(record["path"]).name
        launches[name]=parse(reader.absolute(record,"failed_launch_"+name))
    values={}
    for name in ("INPUT_BINDING.original.json","COHORT_SOURCE_MANIFEST.json","OBSERVED_MANIFEST.json"):
        values[name]=parse(reader.read(root,name,members[name],"failed_"+name))
    need(values["INPUT_BINDING.original.json"]==launches["INPUT_BINDING.root.json"]
         and members["INPUT_BINDING.original.json"]["sha256"]==receipt["input_binding_sha256"],
         "The original complete public input, without new target access")

    audit=fixed["readback"]
    audit_normal=reader.normal({"job_id":audit["normal_job"],**audit["normal"]},"failed_prefix_readback")
    mf=parse(reader.absolute(audit["manifest"],"failed_prefix_readback_manifest.json"))
    need(mf.get("status")=="PASSED" and mf.get("original_job_stays_failed") is True,
         "Successful read-only verification keeps the original failed")
    audit_members=member_map(mf)
    need(len(audit_members)==20,"Full original read-only audit member set")
    reader.absolute(audit["script"],"failed_prefix_readback_script.py")
    audit_values={}
    for name,record in sorted(audit_members.items()):
        audit_values[name]=parse(reader.read(path_root(audit["output"]),name,record,
                                            "failed_readback_"+name,2*1024**2))
    result,proc=audit_values["RESULT.json"],audit_values["PROCESS.json"]
    need(result.get("status")=="PASSED_READ_ONLY_VERIFICATION_OF_FAILED_ORIGINAL"
         and result.get("original_job")==fixed["normal_job"] and result.get("original_status")=="FAILED"
         and result.get("complete_call_counts")==OLD_COUNTS==fixed["expected_counts"]
         and result.get("f32_pairs")==29 and result.get("new_pooling")==0
         and result.get("new_foundation_calls")==0 and result.get("new_target_reads")==0
         and result.get("original_success_relabelled") is False
         and proc.get("status")=="PASSED" and proc.get("error") is None
         and proc.get("normal_job_before")==proc.get("normal_job_after")==audit["normal_job"],
         "Actual complete read-only audit, with no numerical replay")
    report={"normal":original_normal,"readback_normal":audit_normal,"archive":archive,
            "original_status":"FAILED","old_counts":OLD_COUNTS,"old_pairs":29,
            "actual_original_hook_gap":1,"target_reads":0,"new_numerical_operations":0,
            "archive_member_CRC_and_typed_expansion":"Inherited from pinned actual readback and root acceptance; this consumer rehashes the whole ZIP and checks all small audit originals."}
    output.json("FAILED_ENCODER_INPUT_ADMISSION.json",report)
    return {"fixed":fixed,"root":root,"members":members,"controls":controls,"values":values,
            "audit_values":audit_values,"report":report}

