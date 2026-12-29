"""Validate exact original h terminal/log evidence, not a manufactured PASS label."""
import hashlib
import json

def unpack(value):
    if type(value) is not dict or value.get("isError") is not False:
        raise ValueError("Actual successful normal tool envelope")
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    content=value.get("content")
    if type(content) is not list or len(content)!=1 or content[0].get("type")!="text":
        raise ValueError("Complete original normal tool JSON")
    return json.loads(content[0]["text"])

def validate(handoff,*,job,root,commit,science,executor):
    if (handoff.get("schema")!="hepta.joint-v2.success-input-handoff.v1"
        or handoff.get("source_commit")!=commit or handoff.get("source_manifest")!=science
        or handoff.get("execution_manifest")!=executor or handoff.get("normal_job")!=job
        or handoff.get("science_root")!=root+"/science"
        or handoff.get("no_selector_run") is not True
        or handoff.get("no_eval_values_in_handoff") is not True):
        raise ValueError("Root's exact source/normal/pre-result handoff")
    status=unpack(handoff["operator_status"]);logs=unpack(handoff["operator_logs"])
    if (status.get("job_id")!=job or logs.get("job_id")!=job
        or status.get("state")!="succeeded" or status.get("exit_code")!=0
        or status.get("output_complete") is not True or status.get("output_durable") is not True
        or status.get("terminal_publication_confirmed") is not True
        or status.get("terminal_publication_protocol")!=1
        or status.get("timed_out") is not False or status.get("cancelled") is not False
        or status.get("automatic_retry") is not False
        or status.get("launch_nonce")!="47ee73570623d30b9dcd0ba12266fcd8"):
        raise ValueError("Actual v2 normal success/durable terminal required")
    originals={};records={}
    for stream,expected_size in (("stdout",632),("stderr",0)):
        row=logs[stream]
        if type(row.get("bytes_hex")) is not str:
            raise ValueError("Complete original stream bytes")
        raw=bytes.fromhex(row["bytes_hex"])
        if (raw.hex()!=row["bytes_hex"] or len(raw)!=expected_size or row.get("offset")!=0
            or row.get("next_offset")!=expected_size or row.get("size")!=expected_size
            or row.get("eof") is not True or row.get("text")!=raw.decode("utf-8")
            or status.get("log_bytes",{}).get(stream)!={"seen":expected_size,"stored":expected_size}
            or status.get("log_errors",{}).get(stream,"missing") is not None
            or status.get("log_synced",{}).get(stream) is not True
            or status.get("log_truncated",{}).get(stream) is not False):
            raise ValueError("Original full stream/offset/error/sync evidence")
        originals[stream]=raw
        records[stream]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    returned=json.loads(originals["stdout"])
    if (returned.get("passed") is not True or returned.get("errors")!=[]
        or returned.get("archive")!=handoff.get("outer_archive")):
        raise ValueError("Actual original outer return/archive evidence")
    return {"job_id":job,"nonce":status["launch_nonce"],"actual_exit_code":0,
        "output_complete":True,"output_durable":True,"stream_records":records,
        "original_archive":handoff["outer_archive"],
        "pre_eval_inputs":handoff["pre_eval_inputs"],
        "execution_record":handoff["execution_record"],
        "outer_receipt_record":handoff["outer_receipt_record"]}
