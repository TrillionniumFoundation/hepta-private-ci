"""Read-only recovery of an incomplete training prefix; no model imports."""
import hashlib,json,math,os,resource,sys,time,zipfile
from pathlib import Path
START=time.monotonic()
ARCHIVE=Path("/home/qian-qi/work/ndu-head-gram-training-29c21622-20261225-v3/first_training_q1.original.zip")
EXPECTED={"bytes":48018793,"sha256":"39d70d4acd73e161616a8b1a670a998a410a8b09e196b6ff9ca5c8e11e80ac53"}
OUT=Path("/home/qian-qi/work/ndu-head-action-oracle-29c21622-20261225-v1/GRAM_V3_TRAIN_PREFIX_READBACK_V1")
B=.5069809708285984
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(20,25))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
OUT.mkdir(exist_ok=False)
def write(name,obj):
    raw=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    if len(raw)>8<<20:raise ValueError("Bounded readback output")
    with (OUT/name).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if (OUT/name).read_bytes()!=raw:raise OSError("Readback bytes changed")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
before=ARCHIVE.stat()
h=hashlib.sha256()
with ARCHIVE.open("rb") as f:
    for block in iter(lambda:f.read(1<<20),b""):h.update(block)
actual={"bytes":before.st_size,"sha256":h.hexdigest()}
if actual!=EXPECTED or ARCHIVE.is_symlink():raise ValueError("Original complete archive identity")
with zipfile.ZipFile(ARCHIVE) as z:
    infos=z.infolist()
    if len(infos)!=2249 or len(set(x.filename for x in infos))!=2249:raise ValueError("Original membership")
    if z.getinfo("FILE_MANIFEST.json").file_size>1<<20:raise ValueError("Manifest cap")
    manifest=json.loads(z.read("FILE_MANIFEST.json"))
    if set(z.namelist())!=set(manifest["files"])|{"FILE_MANIFEST.json"}:raise ValueError("Original manifest membership")
    def read(name,cap):
        if z.getinfo(name).file_size>cap:raise ValueError("Selected read cap")
        raw=z.read(name)
        if {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}!=manifest["files"][name]:
            raise ValueError("Selected original bytes/CRC: "+name)
        return raw
    failure=json.loads(read("science/FAILURE.json",65536))
    execution=json.loads(read("EXECUTION.json",65536))
    final_counts=json.loads(read("science/QP_FINAL_COUNTERS.json",65536))
    journal=read("science/data/journal.jsonl",64<<20)
    if execution["science_passed"] is not False or execution["child_returncode"]!=1:
        raise ValueError("The failed run must remain failed")
    lines=journal.splitlines(keepends=True)
    if not journal.endswith(b"\n") or len(lines)>30000:raise ValueError("Complete bounded journal")
    records=[json.loads(x) for x in lines]
    if [r["sequence"] for r in records]!=list(range(len(records))):raise ValueError("Journal sequence")
    starts={(r["scope"],r["iteration"]):r for r in records if r["phase"]=="before_gram_request"}
    complete=[r for r in records if r["phase"]=="iteration_complete"]
    trials=[r for r in records if r["phase"]=="trial_returned_before_selection"]
    if len(starts)!=25 or len(complete)!=24 or len(trials)!=72:raise ValueError("Fixed incomplete prefix counts")
    selected_originals=[r for r in records if r["phase"] in ("before_gram_request","iteration_complete","trial_returned_before_selection","actual_bare_before_training")]
    raw_identity=write("SELECTED_ORIGINAL_EVENTS.json",selected_originals)
    summaries=[]
    for scope,wanted in (("query_training",16),("static_training",8)):
        arm=[r for r in complete if r["scope"]==scope]
        if [r["record"]["iteration"] for r in arm]!=list(range(wanted)):raise ValueError("Contiguous original iteration prefix")
        previous=None;output=[]
        for event in arm:
            row=event["record"];start=starts[(scope,row["iteration"])]
            ts=row["trials"]
            old_ce,old_ndu=start["current_ce"],start["current_ndu"]
            if previous is not None and (old_ce,old_ndu,start["head_seal"])!=previous:
                raise ValueError("Original accepted-state continuity")
            if [t["index"] for t in ts]!=[0,1,2]:raise ValueError("Fixed three proposals")
            raw_trials=[x["trial"] for x in trials if x["scope"]==scope and x["iteration"]==row["iteration"]]
            if raw_trials!=ts:raise ValueError("Original returned trial identity")
            eligible=[t for t in ts if t["eligible_for_acceptance"]]
            feasible=old_ce>=B;key="ndu" if feasible else "external_ce"
            valid=[t for t in eligible if not feasible or t["external_ce"]>=B]
            best=min(valid,key=lambda t:(-t[key],t["index"])) if valid else None
            expected=best["index"] if best is not None and best[key]-(old_ndu if feasible else old_ce)>1e-12 else None
            if expected!=row["selected_trial"] or row["accepted"]!=(expected is not None):
                raise ValueError("Recorded selection does not match original fixed rule")
            candidate=None if expected is None else ts[expected]
            after=(old_ce,old_ndu,start["head_seal"]) if candidate is None else (
                candidate["external_ce"],candidate["ndu"],candidate["head_seal"])
            if after!=(row["external_ce"],row["ndu"],row["head_seal"]):raise ValueError("Recorded chosen words")
            if any(not math.isfinite(v) for v in after[:2]):raise ValueError("Finite original scores")
            previous=after
            output.append({k:row[k] for k in ("iteration","phase_name","objective","accepted","selected_trial","head_seal","external_ce","ndu","qp_exact_zero")})
        first=starts[(scope,0)]
        summaries.append({"scope":scope,"completed_iterations":wanted,"accepted_updates":sum(r["accepted"] for r in output),
            "initial_external_ce":first["current_ce"],"initial_ndu":first["current_ndu"],
            "last_completed_external_ce":previous[0],"last_completed_ndu":previous[1],
            "last_completed_head_seal":previous[2],"last_completed_external_gate":previous[0]>=B,
            "iterations":output})
after=ARCHIVE.stat()
if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
    raise ValueError("Original archive changed during read")
result={"schema":"hepta.gram-v3-incomplete-training.readonly-prefix.v1","passed_readback":True,
    "training_run_passed":False,"completed_full_training":False,"selection_sealed":False,
    "original_archive":actual,"archive_path":str(ARCHIVE),"journal_identity":{"bytes":len(journal),"sha256":hashlib.sha256(journal).hexdigest()},
    "journal_records":len(records),"selected_originals":raw_identity,"completed_iterations":24,"returned_trial_records":72,
    "started_requests":25,"arms":summaries,"fixed_hard_reference":B,
    "failure":failure["message"],"final_qp_counters":final_counts,
    "new_model_or_solver_calls":0,"new_training_updates":0,"new_data":0,"old_original_writes":0,
    "interpretation":"Recover original completed query16/static8 prefix only. No new final seven-menu selection, no sample-out result, no completion of the failed32-update training.",
    "wall_seconds":time.monotonic()-START}
identity=write("READBACK.json",result)
write("PROCESS.json",{"status":"PASSED_READONLY","readback_identity":identity,"runtime_job":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"new_scientific_calls":0})
print(json.dumps({"readback":identity,"output":str(OUT),"arms":[{k:v for k,v in arm.items() if k!="iterations"} for arm in summaries]},sort_keys=True))
