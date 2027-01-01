import hashlib, io, json, os, resource, signal, stat, sys, time, zipfile
from pathlib import Path, PurePosixPath
started=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(45,50))
resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024*1024,64*1024*1024))
def timeout(*_): raise RuntimeError("read-only custody deadline")
signal.signal(signal.SIGALRM,timeout)
signal.setitimer(signal.ITIMER_REAL,60)
p=json.load(sys.stdin)
out=Path(p["collection"])
out.mkdir(mode=0o700,exist_ok=False)
def ident(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def canonical(v): return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()
def read(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>64*1024*1024: raise RuntimeError("invalid source file")
        with os.fdopen(fd,"rb",closefd=False) as f: b=f.read()
        z=os.fstat(fd)
        if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)!=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns): raise RuntimeError("source changed during read")
        return b
    finally: os.close(fd)
def save(name,b):
    path=out/name
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f: f.write(b); f.flush(); os.fsync(f.fileno())
    finally: os.close(fd)
    d=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(d)
    finally: os.close(d)
members={}
originals={}
source_namespaces={}
for group,root in (("preparation",Path(p["preparation"])),("evidence",Path(p["evidence"]))):
    paths=sorted(root.iterdir())
    source_namespaces[str(root)]=sorted(x.name for x in paths if not x.name.startswith(".hepta-lock-"))
    for path in paths:
        if path.name.startswith(".hepta-lock-"): continue
        if path.is_dir(): raise RuntimeError("unexpected live subdirectory")
        b=read(path)
        if sum(map(len,members.values()))+len(b)>64*1024*1024: raise RuntimeError("custody source bound")
        name=group+"/"+path.name
        expected=p.get("expected",{}).get(name)
        if expected is not None and ident(b)!=expected: raise RuntimeError("source guard "+name)
        members[name]=b
        originals[name]=(str(path),ident(b))
for name in p["expected"]:
    if name not in members: raise RuntimeError("expected source absent "+name)
if "evidence/RUN_FAILURE.private.json" in members or "evidence/FAILED_CAPTURE.zip" in members: raise RuntimeError("failure present")
result=json.loads(members["evidence/RUN_RESULT.private.json"])
closed=json.loads(members["evidence/CLOSED.json"])
outer=p["outer_status"]
if not (outer["state"]=="succeeded" and outer["exit_code"]==0 and outer["output_complete"] and outer["output_durable"] and outer["terminal_publication_confirmed"] and not outer["automatic_retry"]): raise RuntimeError("outer terminal mismatch")
if not (result["status"]=="passed_frozen_count_numeric_panel" and result["compiler_emissions"]==2 and result["CoreVM_calls"]==48 and result["native_calls"]==48 and result["hia_evaluate_calls"]==1 and result["hia_adopt_calls"]==0 and result["owner_constructed"] is False): raise RuntimeError("frozen numerical scope mismatch")
if not all(closed[x] is True for x in ("service_constructed","service_close_attempted","service_close_returned","journal_close_attempted","journal_closed")) or closed["owner_constructed"] is not False: raise RuntimeError("closure mismatch")
inner=members["evidence/CLOSED_CAPTURE.zip"]
with zipfile.ZipFile(io.BytesIO(inner),"r") as z:
    names=z.namelist()
    if len(names)!=len(set(names)) or len(names)!=91 or sum(x.file_size for x in z.infolist())>96*1024*1024 or z.testzip() is not None: raise RuntimeError("inner archive invalid")
    index=json.loads(z.read("CAPTURE_MANIFEST.json"))
    if len(index["files"])!=90 or not index["successful_service_close"] or index["temporary_state_restart_qualification"]: raise RuntimeError("inner manifest invalid")
    if set(names)!={"CAPTURE_MANIFEST.json"}|{x["path"] for x in index["files"]}: raise RuntimeError("inner namespace invalid")
    for row in index["files"]:
        name=row["path"]
        pp=PurePosixPath(name)
        if pp.is_absolute() or ".." in pp.parts: raise RuntimeError("unsafe archived name")
        b=z.read(name)
        if ident(b)!={"bytes":row["bytes"],"sha256":row["sha256"]}: raise RuntimeError("inner member hash")
        members["closed_original/"+name]=b
    members["closed_original/CAPTURE_MANIFEST.json"]=z.read("CAPTURE_MANIFEST.json")
for name,want in p["capture_expected"].items():
    if name not in members or ident(members[name])!=want: raise RuntimeError("observed capture identity "+name)
if ident(members["closed_original/capture/pred_count_step_v1.so"])!=result["new_image"]: raise RuntimeError("original ELF identity")
if ident(members["closed_original/capture/CANONICAL_CORE.json"])!=result["canonical_core"]: raise RuntimeError("original Core identity")
def inspect_numeric_originals(members, result):
    nchecks=0
    def check(ok,label):
        nonlocal nchecks
        nchecks+=1
        if not ok: raise RuntimeError("raw numeric readback: "+label)
    def decoded(name): return json.loads(members[name])
    manifest=decoded("preparation/COUNT_NUMERIC_MANIFEST.private.json")
    panel=decoded("preparation/NUMERIC_PANEL.json")
    workload=decoded("preparation/NUMERIC_WORKLOAD.json")
    frames=members["preparation/EXPECTED_OUTPUT_FRAMES.bin"]
    measurement=decoded("closed_original/capture/measurements.private.json")
    receipt=decoded("closed_original/capture/evaluation_receipt.private.json")
    costs=decoded("closed_original/capture/full_cost_ledger.private.json")
    context=decoded("closed_original/capture/CONTEXT_MANIFEST.private.json")
    checks=decoded("closed_original/capture/NUMERICAL_CHECKS.json")
    check(ident(members["preparation/COUNT_NUMERIC_MANIFEST.private.json"])["sha256"]==result["manifest_sha256"],"manifest")
    check(result["numerical"]==checks,"original independent checks retained")
    check(ident(frames)==manifest["expected_output_frames"],"full expected frame pack")
    check(len(panel["cases"])==len(workload["cases"])==24,"frozen case count")
    artifact=result["emitted"]["native_artifact"]
    context_ref=result["context"]["context"]
    candidate=result["parsed"]
    check(receipt["context"]==measurement["context"]==costs["context"]==context_ref,"one original context")
    check(receipt["installation"]==manifest["installation"],"installation")
    check(receipt["candidate_artifact"]==receipt["baseline_artifact"]==artifact,"receipt image")
    check(receipt["candidate_core_sha256"]==receipt["baseline_core_sha256"]==candidate["sha256"],"receipt Core")
    check(receipt["build_receipt"]==result["emitted"]["build_receipt"],"build receipt")
    check(receipt["verification_receipts"]==[result["verified"]["verification_receipt"],result["encoding"]["verification_receipt"]],"proof refs")
    check(measurement["workload"]==context["workload"],"frozen workload reference")
    check(measurement["candidate_artifact"]==measurement["baseline_artifact"]==artifact,"measurement image")
    check(measurement["planned_cases"]==24 and measurement["planned_workload_complete"] is True,"planned complete")
    check(set(measurement["reference_runs"])==set(measurement["native_runs"])=={"baseline","candidate"},"exact roles")
    check(costs["external_costs_complete"] is False and costs["full_search_cost_complete"] is False,"cost qualification limits")
    check(len(measurement["observations"])==24,"combined observation count")
    expected_codes=[0]*8+[10]*5+[11]*10+[10]
    check([row["return_code"] for row in panel["cases"]]==expected_codes,"frozen codes")
    expected_steps=[537744,537744,538106,538106,1280618,1280618,1280618,1280618]
    rows=[]
    for i,(plan,case) in enumerate(zip(panel["cases"],workload["cases"])):
        check(plan["index"]==i and case["function"]=="pred_count_step_v1","input ordering")
        initial=[bytes.fromhex(arg["bytes_hex"]) for arg in case["arguments"]]
        output=frames[plan["expected_output_offset"]:plan["expected_output_offset"]+plan["expected_output"]["bytes"]]
        check(ident(output)==plan["expected_output"],"expected output pack slice")
        check(initial[2][8:12]==bytes((1,0,0,0)),"old committed output marker")
        check(len(initial)==3,"three original input roots")
        if i>=8: check(output==initial[2],"negative expected output unchanged")
        else: check(int.from_bytes(output[8:12],"little")==1,"positive expected commit marker")
        expected=[dict(argument=j,byte_length=len(b),kind=("readbuf","readbuf","mutbuf")[j],sha256=hashlib.sha256(b).hexdigest())
                  for j,b in enumerate((initial[0],initial[1],output))]
        check(expected==plan["expected_buffers"],"independent frame digest materialization")
        row={"case":i,"id":plan["id"],"return_code":plan["return_code"],"roles":{}}
        for role in ("baseline","candidate"):
            ref=measurement["reference_runs"][role]
            native=measurement["native_runs"][role]
            normal=native["normal"]
            check(native["traps"]==[],"no separate trap probes")
            for child in (ref,normal):
                check(child["status"]=="returned" and child["started"] is True and child["termination_confirmed"] is True and child["returncode"]==0,"original child terminal")
            rr,nr=ref["report"],normal["report"]
            for report in (rr,nr):
                check(report["complete"] is True and report["planned_cases"]==report["completed_cases"]==24 and report["warmup"]==0 and report["repetitions"]==1 and len(report["observations"])==24,"child count")
            check(rr["native_code_executed"] is False and rr["artifact_sha256"]==candidate["sha256"],"reference identity")
            check(nr["artifact_sha256"]==manifest["expected_image"]["sha256"] and nr["measured_calls"]==24,"native identity/count")
            vr,nn=rr["observations"][i],nr["observations"][i]
            for ob in (vr,nn):
                check(ob["status"]=="returned" and ob["values"]==[plan["return_code"]] and type(ob["values"][0]) is int,"original status code")
                check(ob["buffers"]==expected,"all three complete-buffer digest identities")
            check(nn["mismatch"] is False,"native repeat mismatch")
            check(normal["buffer_snapshots"][i]=={"case":i,"buffers":expected},"original post-exit native snapshot")
            ledger=vr["ledger"]
            check(ledger["status"]=="returned" and ledger["program_sha256"]==candidate["sha256"],"reference ledger identity")
            check(ledger["external_buffers"]==dict(profile="hepta.hia.agent.borrowed-byte-snapshots.v1",byte_length=sum(map(len,initial)),distinct_roots=3,included_in_core_heap_ledger=False),"external snapshot roots")
            tick=ledger["steps"]
            check(type(tick) is int and 0<tick<=1290000 and tick<=10000000,"unchanged tick gates")
            if i<8: check(tick==expected_steps[i],"positive exact opcode ticks")
            check(all(ledger["resources"][k]==0 for k in ("live_bytes","live_owners","live_local_loans","live_chains","live_chain_nodes")),"no live Core resources")
            combined=measurement["observations"][i]
            check(combined["index"]==i and combined["function"]==case["function"] and combined["arguments"]==case["arguments"],"retained original arguments")
            check(combined[role+"_vm"]==vr and combined[role+"_native"]==nn,"combined observations")
            row["roles"][role]={"ticks":tick,"expected_buffers":expected,"reference_returned":True,"native_returned":True}
        check(row["roles"]["baseline"]["ticks"]==row["roles"]["candidate"]["ticks"],"same Core deterministic ticks")
        rows.append(row)
    check(all(receipt[k] is True for k in ("report_complete","planned_workload_complete","termination_confirmed")) and receipt["adopted"] is False and receipt["outcome"]=="unchanged","receipt final state")
    return {"schema":"hepta.pred-count.numeric-readonly-raw-checks.v1","status":"passed_readonly_originals","checks":nchecks,
        "original_reference_cases":48,"original_native_calls":48,"original_compiler_emissions":2,
        "original_native_processes":2,"original_reference_processes":2,"source_of_correctness":"Frozen independent expected frame bytes, hashed against actual complete-buffer observations; not a new VM/native run.",
        "measured_rows":rows,"raw_measurements":ident(members["closed_original/capture/measurements.private.json"]),
        "decoded_actual_output_frames":False,"native_capture_owner":False,"HIA_imports":0,"CoreVM_calls":0,"native_calls":0,"compiler_emissions":0,"science_reexecutions":0}

raw_checks=inspect_numeric_originals(members,result)
raw_checks_bytes=canonical(raw_checks)
members["INDEPENDENT_RAW_READBACK.private.json"]=raw_checks_bytes
for name,value in p["observations"].items(): members["observations/"+name]=canonical(value)
members["COLLECTOR.py"]=Path(__file__).read_bytes() if "__file__" in globals() and Path(__file__).is_file() else p["collector_source"].encode()
summary={"schema":"hepta.pred-count.numeric-r0.readonly-reconciliation.v1","science_reexecutions":0,"HIA_imports":0,"CoreVM_calls":0,"native_calls":0,"compiler_emissions":0,"outer_state":outer["state"],"outer_exit_code":outer["exit_code"],"numeric_result_status":result["status"],"original_compiler_emissions":2,"original_CoreVM_calls":48,"original_native_calls":48,"original_method_count":len(result["methods"]),"new_image":result["new_image"],"canonical_core":result["canonical_core"],"closure":closed,"no_failure_observed":True,"inner_zip":ident(inner),"inner_members":91,"inner_member_hashes":90,"inner_crc_and_all_hashes_verified":True,"captured_source_files":len(originals),"originals_unchanged_after_read":True,"elapsed_seconds":time.monotonic()-started,"scope":"Read-only custody and original numerical receipt inspection of an already-closed job; no HIA service/import/replay/VM/native/owner and no new candidate"}
for name,(path,expected) in originals.items():
    if ident(read(path))!=expected: raise RuntimeError("original changed after capture "+name)
summary["independent_raw_readback"]={**ident(raw_checks_bytes),"checks":raw_checks["checks"]}
for root,names in source_namespaces.items():
    if sorted(x.name for x in Path(root).iterdir() if not x.name.startswith(".hepta-lock-"))!=names: raise RuntimeError("original source namespace changed")
summary_raw=canonical(summary)
members["RECONCILIATION.private.json"]=summary_raw
if len(members)>256 or sum(map(len,members.values()))>128*1024*1024: raise RuntimeError("complete custody payload bound")
index={"schema":"hepta.private-custody.member-index.v1","files":[{"path":n,**ident(b)} for n,b in sorted(members.items())]}
members["MEMBER_MANIFEST.private.json"]=canonical(index)
buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,b in sorted(members.items()): z.writestr(name,b)
raw=buf.getvalue()
save("PRED_COUNT_NUMERIC_R0_PRIVATE.zip",raw)
with zipfile.ZipFile(io.BytesIO(read(out/"PRED_COUNT_NUMERIC_R0_PRIVATE.zip")),"r") as z:
    if z.testzip() is not None or set(z.namelist())!=set(members): raise RuntimeError("durable outer CRC/names")
    for name,b in members.items():
        if z.read(name)!=b: raise RuntimeError("durable outer member mismatch")
save("RECONCILIATION.private.json",summary_raw)
save("INDEPENDENT_RAW_READBACK.private.json",raw_checks_bytes)
receipt={"status":"retained_verified","archive":{"path":str(out/"PRED_COUNT_NUMERIC_R0_PRIVATE.zip"),**ident(raw)},"members":len(members),"hashed_members":len(index["files"]),"all_bytes_read_back":True,"CRC_verified":True,"summary":ident(summary_raw),"elapsed_seconds":time.monotonic()-started,"science_reexecutions":0,"HIA_imports":0,"CoreVM_calls":0,"native_calls":0,"compiler_emissions":0}
receipt["independent_raw_checks"]=raw_checks["checks"]
save("COLLECTION_RECEIPT.private.json",canonical(receipt))
print(json.dumps(receipt,sort_keys=True),flush=True)
sys.stdout.flush(); sys.stderr.flush()
if time.monotonic()-started>=60: raise RuntimeError("custody finished after deadline")
signal.setitimer(signal.ITIMER_REAL,0)
