"""Actual pure-ten source/terminal/log/archive gate; no numerical imports."""
import hashlib
import json
from pathlib import Path
from checked_io import write_bytes,write_json
from group_storage_success import admit_published_qualification

def unwrap(value):
    if type(value) is not dict:raise ValueError("Original MCP object")
    if "content" not in value:return value
    if value.get("isError"):raise ValueError("Original MCP error")
    if value.get("structuredContent") is not None:return value["structuredContent"]
    rows=[x["text"] for x in value["content"] if x.get("type")=="text"]
    if len(rows)!=1:raise ValueError("One complete original JSON response")
    return json.loads(rows[0])

def validate_normal_logs(status_value,logs_value,job_id):
    """Single complete bounded read, exact original stream hex and byte cursors."""
    status=unwrap(status_value);logs=unwrap(logs_value)
    if (status.get("job_id")!=job_id or logs.get("job_id")!=job_id
        or status.get("state")!="succeeded" or status.get("exit_code")!=0
        or status.get("timed_out") is not False or status.get("cancelled") is not False
        or status.get("output_complete") is not True or status.get("output_durable") is not True
        or status.get("terminal_publication_confirmed") is not True
        or status.get("log_synced")!={"stdout":True,"stderr":True}
        or status.get("log_errors")!={"stdout":None,"stderr":None}
        or status.get("log_truncated")!={"stdout":False,"stderr":False}):
        raise ValueError("Actual complete successful normal identity")
    streams={}
    for key in ("stdout","stderr"):
        row=logs[key];n=row["size"];hex_bytes=row["bytes_hex"]
        if (type(n) is not int or not 0<=n<=16384 or row.get("offset")!=0
            or row.get("next_offset")!=n or row.get("eof") is not True
            or type(hex_bytes) is not str or len(hex_bytes)!=2*n):
            raise ValueError("Complete actual normal stream cursors")
        words=bytes.fromhex(hex_bytes)
        if (words.hex()!=hex_bytes or len(words)!=n
            or row.get("text")!=words.decode("utf-8",errors="replace")
            or status["log_bytes"][key]!={"seen":n,"stored":n}):
            raise ValueError("Original normal hex/text/status byte identity")
        streams[key]={"bytes":n,"sha256":hashlib.sha256(words).hexdigest(),"offset":0,"eof":True}
    return {"passed":True,"job_id":job_id,"streams":streams,
            "actual_normal_log_cursors_hex_and_status_counts_match":True}

def admit(binding,protocol,source_files,out,runtime):
    expected=protocol["storage_qualification"]
    desc=binding["storage_qualification"]
    if desc!=expected["binding"]:raise ValueError("Root-frozen actual pure-ten binding")
    raw=runtime.checked(desc,65536)
    write_bytes(Path(out)/"STORAGE_PRIOR_BINDING.original.json",raw)
    prior=json.loads(raw)
    if (prior.get("source_manifest_sha256")!=expected["source_manifest_sha256"]
        or prior.get("executor_manifest_sha256")!=expected["executor_manifest_sha256"]
        or prior.get("published_commit")!=expected["source_commit"]):
        raise ValueError("Actually qualified unchanged group source")
    values={}
    for role in ("NORMAL_STATUS","NORMAL_LOGS"):
        original=runtime.checked(prior["originals"][role],1<<20)
        write_bytes(Path(out)/("STORAGE_"+role+".original.json"),original)
        values[role]=json.loads(original)
    logs=validate_normal_logs(values["NORMAL_STATUS"],values["NORMAL_LOGS"],prior["normal_job_id"])
    write_json(Path(out)/"STORAGE_NORMAL_LOG_GATE_RETURN.json",logs)
    observed=admit_published_qualification(prior,source_files,out,runtime)
    answer={**observed,"binding":desc,"normal_log_consistency":logs,
            "new_pure_case_calls":0,"new_model_calls":0}
    write_json(Path(out)/"STORAGE_QUALIFICATION_RETURN_BEFORE_ASSERT.json",answer)
    return answer
