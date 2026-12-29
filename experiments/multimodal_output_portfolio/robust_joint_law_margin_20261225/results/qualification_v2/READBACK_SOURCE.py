import hashlib,json,os,sys,zipfile
from pathlib import Path
p=json.loads(sys.stdin.read())
root=Path(p["root"]);out=Path(p["out"]);out.mkdir(parents=True,exist_ok=False)
def raw_record(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(name,b):
    path=out/name;path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        v=memoryview(b)
        while v:
            n=os.write(fd,v)
            if type(n) is not int or n<=0:raise OSError("No retained write progress")
            v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=b:raise OSError("Retained readback differs")
def js(v):return (json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()
def unpack(r):
    if r.get("isError"):raise ValueError("Expected successful native control return")
    return r.get("structuredContent") or json.loads(next(x["text"] for x in r["content"] if x["type"]=="text"))
write("READBACK_SOURCE.py",p["readback_source"].encode())
write("H_PROCESS_ORIGINALS.json",js(p["h_originals"]))
status=unpack(p["h_originals"]["status"]);logs=unpack(p["h_originals"]["logs"])
launch=unpack(p["h_originals"]["reconciliation"])
for name in ("stdout","stderr"):
    raw=bytes.fromhex(logs[name]["bytes_hex"]);write("H_"+name.upper()+".bin",raw)
    if (len(raw)!=logs[name]["size"] or not logs[name]["eof"] or logs[name]["next_offset"]!=len(raw)
            or status["log_bytes"][name]!={"seen":len(raw),"stored":len(raw)}
            or not status["log_synced"][name] or status["log_truncated"][name]
            or status["log_errors"][name] is not None):raise ValueError("Incomplete durable log")
if (status["state"]!="succeeded" or status["exit_code"]!=0 or status["timed_out"]
        or not status["output_complete"] or not status["output_durable"]
        or not status["terminal_publication_confirmed"]):raise ValueError("Actual terminal not successful")
if (status["job_id"]!=p["job_id"] or launch["job"]["id"]!=p["job_id"]
        or launch["job"]["idempotency_key"]!=p["original_key"]):raise ValueError("Original job binding differs")
archive=Path(str(root)+".original.zip");ab=archive.read_bytes()
if raw_record(ab)!=p["archive"]:raise ValueError("Original archive identity differs")
members={}
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:raise ValueError("Original CRC failure")
    names=z.namelist()
    if len(names)!=len(set(names)):raise ValueError("Duplicate original members")
    for name in names:
        b=z.read(name)
        if (root/name).read_bytes()!=b:raise ValueError("Original disk/archive mismatch: "+name)
        members[name]=raw_record(b)
    fm=json.loads(z.read("FILE_MANIFEST.json"))
    if set(names)!=set(fm["files"])|{"FILE_MANIFEST.json"}:raise ValueError("Original member set differs")
    for name,record in fm["files"].items():
        if members[name]!=record:raise ValueError("Original declared SHA/size mismatch")
    closure={}
    for prefix,mname,expected in (("source","SOURCE_MANIFEST.json",p["source_manifest"]),
                                   ("executor","EXECUTOR_MANIFEST.json",p["executor_manifest"])):
        mb=z.read(prefix+"/"+mname)
        if raw_record(mb)["sha256"]!=expected:raise ValueError("Frozen manifest mismatch")
        sm=json.loads(mb)
        for name,record in sm["files"].items():
            if raw_record(z.read(prefix+"/"+name))!=record:raise ValueError("Frozen member mismatch")
        closure[prefix]={"manifest":raw_record(mb),"members":len(sm["files"])}
    result=json.loads(z.read("science/data/RESULT.json"))
    if (result["passed"] is not True or result["role"]!="qualify"
            or result["source_commit"]!=p["commit"] or result["source_manifest"]!=p["source_manifest"]
            or result["case_counts"]!={"arithmetic":10,"exp":15,"log":10,"refusal":12}
            or len(result["cases"])!=47 or not all(x["passed"] is True for x in result["cases"])
            or result["model_calls"]!=0 or result["private_input_reads"]!=0 or result["old_517_reads"]!=0):
        raise ValueError("Original fixed qualification record differs")
    journal=z.read("science/data/journal.jsonl")
    journal_rows=[json.loads(line) for line in journal.splitlines()]
    for name,path in (("RESULT.json","science/data/RESULT.json"),("ADMISSION.json","science/ADMISSION.json"),
                      ("PROCESS.json","science/PROCESS.json"),("CHILD_INTENT.json","CHILD_INTENT.json"),
                      ("EXECUTION.json","EXECUTION.json"),("ORIGINAL_FILE_MANIFEST.json","FILE_MANIFEST.json"),
                      ("ORIGINAL_SOURCE_MANIFEST.json","source/SOURCE_MANIFEST.json"),
                      ("ORIGINAL_EXECUTOR_MANIFEST.json","executor/EXECUTOR_MANIFEST.json")):
        write(name,z.read(path))
readback={"read_only_originals":True,"new_scientific_calls":0,"new_solver_calls":0,
          "archive":raw_record(ab),"archive_path":str(archive),"members":members,
          "member_count":len(members),"all_crc_sha_size_and_local_bytes_equal":True,
          "closure":closure,"journal":raw_record(journal),"journal_rows":len(journal_rows),
          "h_status":status,"h_launch_reused":launch["reused"],
          "prior_internal_error_attempts_not_reclassified":"UNKNOWN",
          "case_counts":result["case_counts"],"all_47_original_passed_fields":True,
          "new_numeric_bounds_computed":False}
write("ARCHIVE_READBACK.json",js(readback))
summary={"status":"PASSED_ORIGINAL_QUALIFICATION_AND_READONLY_RETENTION",
         "source_commit":p["commit"],"source_manifest":p["source_manifest"],
         "executor_manifest":p["executor_manifest"],"actual_job_id":p["job_id"],
         "actual_launch_nonce":status["launch_nonce"],"original_key":p["original_key"],
         "h_reused":launch["reused"],"earlier_transport_effects":"UNKNOWN",
         "observed_qualification_cases":47,"case_counts":result["case_counts"],
         "engine_counts":result["engine_counts"],"journal_calls":result["journal_calls"],
         "phase_wall_seconds":result["phase_wall_seconds"],"archive":raw_record(ab),
         "archive_path":str(archive),"scope":"fixed synthetic qualification only",
         "new_readback_scientific_evaluations":0,"diagnostic_executed":False}
write("SUMMARY.json",js(summary))
receipt=Path(str(root)+".RECEIPT.json").read_bytes();write("ORIGINAL_RECEIPT.json",receipt)
manifest={"files":{str(x.relative_to(out)):raw_record(x.read_bytes()) for x in sorted(out.rglob("*")) if x.is_file()}}
write("HANDOFF_MANIFEST.json",js(manifest))
base="experiments/multimodal_output_portfolio/robust_joint_law_margin_20261225/results/qualification_v2"
chosen=[x for x in sorted(out.iterdir()) if x.is_file() and x.suffix in (".json",".py")]
group={"tree_elements":[{"path":base+"/"+x.name,"mode":"100644","type":"blob","content":x.read_text()} for x in chosen]}
write("PUBLICATION_GROUP.json",js(group))
handoff={"source_commit":p["commit"],"output":str(out),"archive":raw_record(ab),
         "archive_path":str(archive),"publication_group":raw_record((out/"PUBLICATION_GROUP.json").read_bytes()),
         "handoff_manifest":raw_record((out/"HANDOFF_MANIFEST.json").read_bytes()),
         "job_id":p["job_id"],"diagnostic_executed":False}
write("FINAL_HANDOFF.json",js(handoff))
print(json.dumps(handoff,sort_keys=True))
