"""Independent R17 saved-byte and stored-interval review; no operator evaluation."""
import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(20,25))
resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import gzip,hashlib,io,json,math,stat,struct,tarfile,zipfile
from fractions import Fraction as F
from pathlib import Path
BASE=Path.home()/"work"/"hcsn-audit-3c210f35677b"
REQUEST="hcsn-state-clock-transform-r17-20261231-v1"
ROOT=BASE/REQUEST
ARTIFACTS=BASE/"r17-rog-artifacts-20261231-v1"
DEST=BASE/"r17-collected-7295b180-20261231-v1"
POST_STDOUT="{\"acceptance\": true, \"child_processes_started\": 0, \"elapsed_seconds_after_final_receipt\": 2.8768639769987203, \"entry_returned\": true, \"external_terminal_and_collect_still_required\": true, \"pid\": 2482005, \"provider\": \"rog\", \"receipt_identity\": {\"bytes\": 78209, \"sha256\": \"37be0da8273951d8096a3cd4f4bcf9e7a1617ed49ec521c7657ae0c6d4e88c79\"}, \"request_id\": \"hcsn-state-clock-transform-r17-20261231-v1\", \"schema\": \"hepta.hcsn.r17.post-zip-collection.v1\", \"status\": \"completed\", \"stdout_not_in_ZIP\": true, \"wrapper_execution_id\": \"dd86012b-3a6f-4e90-818c-f7a841509ec8\"}\n"
TERMINAL=json.loads("{\"job_id\":\"1a2ce20deaf-13a23-5f54\",\"at_unix_ms\":1798754594031,\"state\":\"succeeded\",\"exit_code\":0,\"output_complete\":true,\"output_durable\":true,\"terminal_publication_confirmed\":true,\"timed_out\":false,\"cancelled\":false,\"log_bytes\":{\"stderr\":{\"seen\":0,\"stored\":0},\"stdout\":{\"seen\":564,\"stored\":564}},\"log_synced\":{\"stderr\":true,\"stdout\":true},\"log_truncated\":{\"stderr\":false,\"stdout\":false},\"log_errors\":{\"stderr\":null,\"stdout\":null}}")
RECEIPT_PIN={"bytes":78209,"sha256":"37be0da8273951d8096a3cd4f4bcf9e7a1617ed49ec521c7657ae0c6d4e88c79"}
RESULT_PIN={"bytes":40682,"sha256":"f65d63290548022edeab902230fbda80be5ec5765ab54cb5418d2d589c3c586d"}
BOOTSTRAP_PIN={"bytes":6884,"sha256":"181630d747552ddbbcf219ee043b1974301b1321df4f661a3a495960c46f30c4"}
PAYLOAD_PIN={"bytes":138505,"sha256":"7295b18004344887608554a7abd0d2837d9f5bb543707cc4a89603e3252104c6"}
TRANSFORM_NAMES=("L","dx","dxx","dshape","dscale","robin")
RENEWAL_NAMES=("event_measure_laplace","mean_count_laplace","second_count_moment_laplace",
               "event_dshape","event_dscale","event_dh")
def need(value,message):
    if not value:raise ValueError(message)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path,cap=32<<20):
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap,
         "Bounded regular unaliased input "+path.name)
    raw=path.read_bytes();after=path.lstat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
         and len(raw)==before.st_size,"Stable exact read")
    return raw
def jsonbytes(value):return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        need(stream.write(raw)==len(raw),"Complete write");stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600);need(read(path)==raw,"Exact written readback")
def checkpoint():
    pending=DEST/"READBACK.json.pending"
    put(pending,jsonbytes(report));os.replace(pending,DEST/"READBACK.json")
def bundle(name,table):
    target=DEST/name
    with target.open("xb") as stream:
        with gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0,compresslevel=6) as zipped:
            with tarfile.open(fileobj=zipped,mode="w",format=tarfile.USTAR_FORMAT) as archive:
                for relative,raw in sorted(table.items()):
                    info=tarfile.TarInfo(relative);info.size=len(raw)
                    info.mode=0o600;info.mtime=0;info.uid=info.gid=0
                    archive.addfile(info,io.BytesIO(raw))
        stream.flush();os.fsync(stream.fileno())
    target.chmod(0o600)
    with tarfile.open(target,"r:gz") as check:
        need([x.name for x in check.getmembers()]==sorted(table),"Repacked membership")
        for row in check:
            need(row.isfile() and check.extractfile(row).read()==table[row.name],"Repacked exact member")
    return pin(read(target))
need(not DEST.exists(),"Existing collection identity: read its result, do not repeat")
DEST.mkdir(mode=0o700)
report={"schema":"hepta.hcsn.r17.independent-collected-saved-arithmetic.v1",
        "status":"started","accepted":False,"request_id":REQUEST,"files":{},"members":[],
        "failures":[],"new_scientific_calls":0,"model_imports":0,"ODE":0,"LP":0,
        "new_random_data":0,"new_transforms":0,"new_renewals":0,"new_encoded_vectors":0}
checkpoint();code=2
try:
    need(os.statvfs(DEST).f_bavail*os.statvfs(DEST).f_frsize>=64*(1<<20),"Archive space")
    need(TERMINAL["job_id"]=="1a2ce20deaf-13a23-5f54" and TERMINAL["state"]=="succeeded"
         and TERMINAL["exit_code"]==0 and all(TERMINAL[k] is True for k in
         ("output_complete","output_durable","terminal_publication_confirmed"))
         and not TERMINAL["timed_out"] and not TERMINAL["cancelled"],"Original H terminal")
    receipt_raw=read(ARTIFACTS/"R17_RECEIPT.json")
    need(pin(receipt_raw)==RECEIPT_PIN,"Original final receipt anchored in actual stdout")
    receipt=json.loads(receipt_raw);post=json.loads(POST_STDOUT)
    need(post["receipt_identity"]==RECEIPT_PIN and post["request_id"]==REQUEST
         and post["acceptance"] is True and post["stdout_not_in_ZIP"] is True
         and post["elapsed_seconds_after_final_receipt"]<120,"Exact post-ZIP anchor")
    need(receipt["request_id"]==REQUEST and receipt["acceptance"] is True
         and receipt["status"]=="completed" and not receipt["failures"]
         and not receipt["postflight_failures"] and len(receipt["gates"])==15
         and all(x is True for x in receipt["gates"].values()),"Fifteen outer gates")
    need(post["wrapper_execution_id"]==receipt["wrapper_execution_id"]
         and post["pid"]==receipt["runtime"]["pid"] and receipt["child_processes_started"]==0,
         "Same wrapper identity and zero children")
    archive=receipt["archive"]
    need(archive["status"]=="completed" and archive["all_members_verified"] is True
         and len(archive["parts"])==12 and len(archive["members"])<=192,"Original archive record")
    expected_names=["R17_ARTIFACT_%02d.zip"%i for i in range(12)]
    expected_names+=["R17_RECEIPT.json","R17_BOOTSTRAP_RECEIPT.json"]
    need(sorted(p.name for p in ARTIFACTS.iterdir())==sorted(expected_names),"Exact fourteen outputs")
    rawfiles={};members={}
    for row in archive["parts"]:
        raw=read(ARTIFACTS/row["name"],3<<20)
        need(pin(raw)=={k:row[k] for k in ("bytes","sha256")},"ZIP byte identity")
        rawfiles["artifacts/"+row["name"]]=raw;report["files"][row["name"]]=pin(raw)
    rawfiles["artifacts/R17_RECEIPT.json"]=receipt_raw
    bootstrap_raw=read(ARTIFACTS/"R17_BOOTSTRAP_RECEIPT.json")
    need(pin(bootstrap_raw)==BOOTSTRAP_PIN,"Original bootstrap")
    rawfiles["artifacts/R17_BOOTSTRAP_RECEIPT.json"]=bootstrap_raw
    for name in ("R17_RECEIPT.json","R17_BOOTSTRAP_RECEIPT.json"):
        report["files"][name]=pin(rawfiles["artifacts/"+name])
    need(sum(x["bytes"] for x in report["files"].values())<32<<20,"Fourteen output total")
    for number in range(12):
        rows=[r for r in archive["members"] if r["part"]==number]
        with zipfile.ZipFile(io.BytesIO(rawfiles["artifacts/R17_ARTIFACT_%02d.zip"%number]),"r") as z:
            need(z.namelist()==[r["name"] for r in rows],"Exact ordered ZIP namespace")
            for row in rows:
                name=row["name"];path=Path(name);info=z.getinfo(name)
                need(not path.is_absolute() and ".." not in path.parts and name not in members,
                     "Unique safe member path")
                need(info.compress_type==zipfile.ZIP_STORED and not info.is_dir(),"Original stored member")
                raw=z.read(name);need(pin(raw)=={k:row[k] for k in ("bytes","sha256")},"Every member byte pin")
                members[name]=raw;report["members"].append(row)
    need(len(members)==len(archive["members"]) and sum(map(len,members.values()))==archive["raw_bytes"],
         "All original raw members")
    need(members["BOOTSTRAP_BEFORE_EXEC.json"]==bootstrap_raw,"Same immutable bootstrap receipt")
    need(pin(members["ORIGINAL_PAYLOAD.py"])==PAYLOAD_PIN,"Actual ROG source payload")
    result_raw=members["science/RESULTS.json"];need(pin(result_raw)==RESULT_PIN,"Full original result")
    result=json.loads(result_raw);science_receipt=json.loads(members["science/EXECUTION_RECEIPT.json"])
    need(science_receipt["result"]=={"name":"RESULTS.json",**RESULT_PIN},"Original result receipt")
    need(result["accepted"] is True and result["status"]=="accepted" and not result["failures"]
         and len(result["checks"])==12 and all(v is True for v in result["checks"].values()),
         "All twelve original scientific gates")
    need(result["source_before"]==result["source_after"],"Source before/after")
    for source in result["source_before"]["files"]:
        need(pin(members["sources/"+source["path"]])=={k:source[k] for k in ("bytes","sha256")},
             "Saved full scientific source")
    need(pin(members["sources/tools/hcsn/state_clock_transform_20261231_r17/SOURCE_MANIFEST.json"])
         ==result["source_before"]["manifest"],"Saved exact source manifest")
    counts=result["budget"]["counts"]
    need(not result["budget"]["blocked"] and
         all(counts[k]==v for k,v in result["budget"]["logical_expected"].items())
         and all(counts.get(k,0)<=v for k,v in result["budget"]["limits"].items()),"Fixed counts and limits")
    need(all(result[k]==0 for k in ("new_ODE_solves","new_stochastic_paths","BP_calls",
         "gradient_descent_steps","new_parameter_fields","child_processes_started_by_qualification"))
         and result["runtime_adopted"] is False,"Original forbidden calls zero")
    need(len(result["transforms"])==36 and len(result["renewals"])==9
         and len(result["final_vector_readbacks"])==45 and result["qualified_operator_vectors"]==45,
         "Original 36/9/45 panel")
    stats={};component_checks=0;vector_bytes=0
    for group,names in (("transforms",TRANSFORM_NAMES),("renewals",RENEWAL_NAMES)):
        for row in result[group]:
            for kind in ("artifact","vector"):
                target=row[kind]
                need(pin(members["science/"+target["name"]])=={k:target[k] for k in ("bytes","sha256")},
                     "Saved numeric/vector identity")
            record=json.loads(members["science/"+row["artifact"]["name"]])
            vector=members["science/"+row["vector"]["name"]];enc=record["encoding"]
            need(len(vector)==48 and vector.hex()==enc["actual_bytes_hex"] and
                 tuple(c["name"] for c in enc["components"])==names,"Actual vector format and readout order")
            values=struct.unpack("<6d",vector);vector_bytes+=len(vector);widths=[];errors=[]
            for item,value in zip(enc["components"],values):
                need(math.isfinite(value),"Finite stored float")
                a,b=map(F,item["interval"]);exact=F.from_float(value)
                width=b-a;error=max(abs(exact-a),abs(exact-b))
                need(a<=b and width==F(item["width"]) and exact==F(item["stored_exact"])
                     and value.hex()==item["float_hex"] and error==F(item["error_upper"])
                     and width<=F(1,10**20) and error<=F(1,10**12) and item["accepted"] is True,
                     "Independent exact stored-float interval arithmetic")
                key=group+"."+item["name"]
                old=stats.get(key,{"max_width":F(0),"max_error":F(0)})
                old["max_width"]=max(old["max_width"],width);old["max_error"]=max(old["max_error"],error)
                stats[key]=old;component_checks+=1;widths.append(width);errors.append(error)
            need(max(widths)==F(row["max_interval_width"]) and max(errors)==F(row["max_encoded_error"]),
                 "Per-vector maxima")
    need(component_checks==270 and vector_bytes==2160,"Exact stored component/byte totals")
    resources=receipt["resources"]
    need(resources["AS"]==[256<<20,256<<20] and resources["CPU"]==[75,80]
         and resources["FSIZE"]==[4<<20,4<<20] and resources["CORE"]==[0,0]
         and resources["affinity"]==[0]
         and resources["cgroup"]["cpu_max"]=="100000 100000"
         and resources["cgroup"]["memory_max"]==str(384<<20),"Actual original resource contract")
    need(0<=receipt["entry_finished_seconds"]-receipt["entry_started_seconds"]<=60
         and science_receipt["elapsed_through_final_result_write"]<=60,"Complete scientific clock")
    report.update(original_result=RESULT_PIN,original_receipt=RECEIPT_PIN,
        original_bootstrap=BOOTSTRAP_PIN,original_payload=PAYLOAD_PIN,
        scientific_execution_id=result["execution_id"],wrapper_execution_id=receipt["wrapper_execution_id"],
        scientific_gates=result["checks"],wrapper_gates=receipt["gates"],
        logical_counts=counts,logical_expected=result["budget"]["logical_expected"],
        independent_saved_component_checks=component_checks,actual_vector_bytes=vector_bytes,
        qualified_operator_vectors=45,
        maxima={k:{kk:{"exact":str(vv),"approx":float(vv)} for kk,vv in v.items()} for k,v in stats.items()},
        original_scientific_seconds= science_receipt["elapsed_through_final_result_write"],
        original_complete_runpy_seconds=receipt["entry_finished_seconds"]-receipt["entry_started_seconds"],
        original_whole_seconds_after_final_receipt=post["elapsed_seconds_after_final_receipt"],
        original_timings=receipt["timings"],original_usage=receipt["usage"],
        original_resource_values={k:resources[k] for k in ("AS","CPU","FSIZE","CORE","affinity")},
        original_cgroup_limits={k:resources["cgroup"][k] for k in ("cpu_max","memory_max")},
        original_terminal=TERMINAL,post_zip_stdout=post)
    # The process is already terminal; this reads its former PID only and never signals it.
    proc=Path("/proc")/str(receipt["runtime"]["pid"])/"stat"
    try:
        observed=int(proc.read_text().rsplit(")",1)[1].split()[19])
        absent=observed!=receipt["runtime"]["proc_start_ticks"]
        report["original_process_observation"]={"kind":"PID_reused" if absent else "same_identity_present",
                                                 "same_original_start_ticks":not absent}
    except FileNotFoundError:
        absent=True;report["original_process_observation"]={"kind":"PID_absent"}
    need(absent,"Original single process is no longer present")
    rawfiles["logs/POST_ZIP_STDOUT.log"]=POST_STDOUT.encode()
    rawfiles["logs/POST_ZIP_STDERR.log"]=b""
    rawfiles["control/ORIGINAL_TERMINAL.json"]=jsonbytes(TERMINAL)
    rawfiles["control/ROG_PREFLIGHT.json"]=read(BASE/"r17_rog_preflight_20261231_v1.json")
    rawfiles["control/WRAPPER_STATUS.json"]=read(ROOT/"WRAPPER_STATUS.json")
    report["private_original_bundle"]=bundle("ORIGINAL_PROVIDER_OUTPUTS.tar.gz",rawfiles)
    host=result["environment"]["uname"]["nodename"];home=str(Path.home())
    def redacted(value):
        if isinstance(value,str):return value.replace(str(ROOT),"$RUN_ROOT").replace(home,"$HOME").replace(host,"<private-hostname>")
        if isinstance(value,list):return [redacted(x) for x in value]
        if isinstance(value,dict):return {k:redacted(v) for k,v in value.items()}
        return value
    public={};redactions=[]
    for name,raw in members.items():
        if not (name.startswith(("science/","sources/","runner/")) or name=="ORIGINAL_PAYLOAD.py"):continue
        if home.encode() in raw or host.encode() in raw:
            need(name.endswith(".json"),"Only metadata JSON redacted")
            changed=jsonbytes(redacted(json.loads(raw)));newname=name[:-5]+"_PUBLIC.json"
            public[newname]=changed
            redactions.append({"original_name":name,"original":pin(raw),"public_name":newname,
                               "public":pin(changed),"scope":"Only runtime home paths and hostname strings"})
        else:public[name]=raw
    public["collection/R17_RECEIPT_PUBLIC.json"]=jsonbytes(redacted(receipt))
    public["collection/POST_ZIP_STDOUT.log"]=POST_STDOUT.encode()
    public["collection/ORIGINAL_TERMINAL.json"]=jsonbytes(TERMINAL)
    public["collection/PUBLICATION_REDACTIONS.json"]=jsonbytes(redactions)
    for name,raw in public.items():
        need(home.encode() not in raw and host.encode() not in raw,"No private runtime path or hostname")
    report["public_scientific_bundle"]=bundle("PUBLIC_SCIENCE_RAW.tar.gz",public)
    report["public_scientific_members"]=[{"name":k,**pin(v)} for k,v in sorted(public.items())]
    report["publication_redactions"]=redactions
    put(DEST/"RESULTS_PUBLIC.json",public.get("science/RESULTS_PUBLIC.json",result_raw))
    put(DEST/"R17_RECEIPT_PUBLIC.json",public["collection/R17_RECEIPT_PUBLIC.json"])
    for name,raw in (("RESULTS_ORIGINAL.json",result_raw),("R17_RECEIPT_ORIGINAL.json",receipt_raw)):
        put(DEST/name,raw)
    report["all_original_members_verified"]=True
    report["all_original_artifacts_unchanged"]=all(pin(read(ARTIFACTS/name))==expected
                                                for name,expected in report["files"].items())
    need(report["all_original_artifacts_unchanged"],"Original fourteen outputs unchanged")
    report["accepted"]=True;report["status"]="completed";code=0
except BaseException as error:
    report["status"]="failed";report["failures"].append({"type":type(error).__name__,"message":str(error)})
finally:
    report["elapsed_seconds"]=time.monotonic()-START
    report["collector_resources"]={"affinity":sorted(os.sched_getaffinity(0)),
         "AS_bytes":resource.getrlimit(resource.RLIMIT_AS)[0],
         "user_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime,
         "system_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_stime,
         "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    checkpoint()
print(json.dumps({"accepted":report["accepted"],"status":report["status"],"destination":str(DEST),
    "report":pin(read(DEST/"READBACK.json")),"member_count":len(report["members"]),
    "elapsed_seconds":report["elapsed_seconds"],"failures":report["failures"],
    "public_scientific_bundle":report.get("public_scientific_bundle"),
    "private_original_bundle":report.get("private_original_bundle"),
    "independent_saved_component_checks":report.get("independent_saved_component_checks"),
    "new_scientific_calls":0,"model_imports":0},sort_keys=True),flush=True)
raise SystemExit(code)
