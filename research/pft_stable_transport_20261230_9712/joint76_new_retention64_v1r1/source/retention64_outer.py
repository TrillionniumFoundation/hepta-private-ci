"""One owned bounded retention64 child, full raw capture archive, wait4 costs."""
import argparse
import io
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import retention64_inputs as I
from wire_process_cleanup_v2 import cleanup_child, finalize_cost, observe_terminal

TOTAL = 30 << 20
RECEIPT_CAP = 262144
LIMITS = {
    "INTENT.json":32768, "retention.stdout":65536, "retention.stderr":1048576,
    "science/PROCESS_LIMITS.json":16384, "science/LOAD_SCHEMA.private.json":262144,
    "science/EXCEPTION.private.json":262144, "science/RETENTION64_RESULTS.json":1048576,
    "science/RETENTION_INPUTS.json":65536, "science/LEAKAGE_REPORT.json":65536,
}
for name, tag in (("parent_a","PARENT_NEW32"),("parent_b","PARENT_NEW32"),
                  ("candidate_a","KL_NEW32"),("candidate_b","KL_NEW32")):
    LIMITS["science/captures/"+name+"/FORWARD_EVENTS.jsonl"] = 262144
    LIMITS["science/captures/"+name+"/"+tag+".npz"] = 6456250
DIRECTORIES = {"science","science/empty_hf_cache","science/empty_hf_cache/hub","science/captures"} | {
    "science/captures/"+name for name in ("parent_a","parent_b","candidate_a","candidate_b")}


def fail(result, stage, error):
    result["errors"].append({"stage":stage,"type":type(error).__name__,"message":str(error)[:1024]})


def constrain():
    def bound(kind, soft, hard):
        a,b = resource.getrlimit(kind)
        hard = hard if b == resource.RLIM_INFINITY else min(hard,b)
        soft = soft if a == resource.RLIM_INFINITY else min(soft,a)
        resource.setrlimit(kind,(min(soft,hard),hard))
        return list(resource.getrlimit(kind))
    result = {"CPU":bound(resource.RLIMIT_CPU,500,510),"AS":bound(resource.RLIMIT_AS,8<<30,8<<30),
        "FSIZE":bound(resource.RLIMIT_FSIZE,32<<20,32<<20),"CORE":bound(resource.RLIMIT_CORE,0,0),
        "NOFILE":bound(resource.RLIMIT_NOFILE,128,128)}
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<15:
        os.nice(15-os.nice(0))
    I.require(len(os.sched_getaffinity(0))==1 and os.nice(0)>=15,"PARENT_CPU_AFFINITY_NICE")
    return {"rlimits":result,"affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.nice(0),"AS_is_not_RSS_limit":True}


def snapshot(path, cap, result):
    c = result["io"]
    I.bump(c,"artifact_opens_attempted")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    I.bump(c,"artifact_opens_returned")
    try:
        a = os.fstat(fd)
        I.require(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=cap,"ARTIFACT_TYPE_SIZE")
        I.bump(c,"artifact_reads_attempted")
        with os.fdopen(fd,"rb",closefd=False) as stream:
            raw = stream.read(cap+1)
            I.bump(c,"artifact_reads_returned")
            I.bump(c,"artifact_bytes_returned",len(raw))
        b = os.fstat(fd)
        fields = lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        I.require(fields(a)==fields(b) and len(raw)==b.st_size,"ARTIFACT_STABLE_READ")
        I.bump(c,"artifact_hashes_attempted")
        pin = I.identity(raw)
        I.bump(c,"artifact_hashes_returned")
        return pin,raw
    finally:
        I.bump(c,"artifact_closes_attempted")
        os.close(fd)
        I.bump(c,"artifact_closes_returned")


def scan(out,result,hash_files):
    records,stack,entries,total = {},[("",out)],0,0
    if hash_files:
        result["inventory_complete"] = False
        result["artifacts"] = records
    while stack:
        rel,folder = stack.pop()
        I.bump(result["io"],"output_scans_attempted")
        with os.scandir(folder) as scan:
            for entry in scan:
                entries += 1
                I.bump(result["io"],"output_entries_examined")
                I.require(entries<=48,"OUTPUT_ENTRY_CAP")
                name = str(Path(rel)/entry.name)
                s = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    I.require(name in DIRECTORIES,"OUTPUT_DIRECTORY")
                    stack.append((name,Path(entry.path)))
                    continue
                I.require(stat.S_ISREG(s.st_mode) and name in LIMITS,"OUTPUT_FILE")
                I.require(0<=s.st_size<=LIMITS[name],"OUTPUT_FILE_CAP")
                total += s.st_size
                I.require(total<=TOTAL and len(records)<24,"OUTPUT_RAW_TOTAL_OR_COUNT")
                records[name] = {"bytes":s.st_size}
                if hash_files:
                    try:
                        records[name],_ = snapshot(Path(entry.path),LIMITS[name],result)
                    except BaseException as error:
                        fail(result,"artifact:"+name,error)
                        records[name]["identity_unavailable"] = True
        I.bump(result["io"],"output_scans_returned")
    result["raw_output_observation"] = {"files":len(records),"bytes":total}
    if hash_files:
        result["inventory_complete"] = all("sha256" in pin and not pin.get("identity_unavailable")
                                           for pin in records.values())
    return records


def check_child(result,raw):
    child = I.parse(raw)
    result["child_reported"] = {k:child.get(k) for k in ("status","completed","all_measurements_completed",
        "retention_gate_passed","aggregate","stage","forward_counts","tokenizer_counts","load_counts",
        "parent_restored_bitwise","failure","cleanup_errors")}
    I.require(child.get("completed") is True and child.get("all_measurements_completed") is True and
              child.get("cleanup_errors")==[] and child.get("parent_restored_bitwise") is True,
              "CHILD_COMPLETE_AND_RESTORED")
    I.require(child["source_before"]==child["source_after"]==result["source_before"] and
              child["source_freeze_sha256"]==result["source_freeze_sha256"] and
              child["input_paths_identity"]==result["input_paths_identity"],"CHILD_SOURCE_PATH_CHAIN")
    I.require(child["input_before"]==child["input_after"]==I.ASSETS and
              child["metadata_admission_completed_before_numeric_imports"] is True,"CHILD_ASSET_CHAIN")
    f = child["forward_counts"]
    S = child["new_inputs_before_model"]["S"]
    I.require(type(S) is int and 512<=S<=2048 and
              all(f[k]==128 for k in ("attempted","invoked","returned","native_schema_validated")) and
              all(f[k]==2*S for k in ("reserved_input_positions","invoked_input_positions",
                                     "returned_input_positions","validated_input_positions")),"CHILD_FORWARD_COUNTS")
    tk = child["tokenizer_counts"]
    I.require(all(tk[k]==1 for k in ("init_attempted","init_returned","init_validated")) and
              all(tk[k]==64 for k in ("encode_attempted","encode_returned","encode_validated",
                                     "decode_attempted","decode_returned","decode_validated")) and
              child["leakage"]["status"]=="passed" and child["leakage"]["conflicts"]==[],
              "FIXED_TOKEN_SCREEN_COMPLETED")
    I.require(child["candidate_install_attempted"]==child["candidate_install_completed"]==1 and
              child["candidate_views_attempted"]==child["candidate_views_returned"]==
              child["candidate_views_validated"]==1 and
              all(v==1 for v in child["load_counts"].values()),"ONE_LOAD_AND_INSTALL")
    I.require(all(child[k]==0 for k in ("candidate_constructions","new_RNE","weight_solve",
              "optimizer_or_backprop","old_forward_replay","old_NPZ_decode","free_generation")),
              "FORBIDDEN_WORK_COUNTS")
    I.require(len(child["captures"])==4 and len(child["measurement_records"])==64 and
              len(child["forward_records"])==128,"FULL_CAPTURE_RECORDS")
    for capture,spec in zip(child["captures"],result["protocol"]["captures"]):
        I.require(capture["spec"]==spec and capture["constructor_attempted"]==
                  capture["constructor_returned"]==capture["close_attempted"]==capture["close_returned"]==1 and
                  capture["cleanup_errors"]==[] and len(capture["records"])==32,"CAPTURE_LIFECYCLE")
        counts = capture["legacy_counts"]
        I.require(all(counts[k]==32 for k in
                  ("attempted","model_invocations","returned_before_validation","validated")) and
                  set(capture["artifacts"])=={spec["legacy_tag"]},"CAPTURE_COMPLETE_COUNTS")
        record = capture["artifacts"][spec["legacy_tag"]]
        name = "science/"+spec["path"]
        I.require(result["artifacts"][name]=={k:record[k] for k in ("bytes","sha256")} and
                  record["arrays"]["logits"]["shape"]==[32,50304] and
                  record["arrays"]["hidden"]["shape"]==[32,128] and
                  record["arrays"]["call_ids"]["shape"]==[32] and
                  record["raw_payload_bytes"]==6455552,"FULL_ARRAY_ARTIFACTS")
    for key,name in (("new_inputs_before_model","RETENTION_INPUTS.json"),("leakage_record","LEAKAGE_REPORT.json")):
        pin = child[key]["identity"] if key=="new_inputs_before_model" else child[key]
        I.require(pin["path"]==name and result["artifacts"]["science/"+name]==
                  {k:pin[k] for k in ("bytes","sha256")},"INPUT_FREEZE_ARTIFACT")
    aggregate = child["aggregate"]
    I.require(type(child["retention_gate_passed"]) is bool and
              child["retention_gate_passed"] is aggregate["all_retention"] and
              aggregate["prefixes"]==64 and aggregate["joint_retention_passes"]==
              sum(r["passed"] for r in child["measurement_records"]),"RETENTION_GATE_RECORD")
    expected = "completed_passed" if child["retention_gate_passed"] else "completed_negative"
    I.require(child["status"]==expected,"NEGATIVE_MEASUREMENT_IS_COMPLETED")
    result["scientific_completed"] = True
    result["retention_gate_passed"] = child["retention_gate_passed"]


def archive_all(out,freeze,result):
    started = time.monotonic()
    deadline = started+10
    trace = {"attempted":1,"completed":0,"members_written":0,"input_bytes_returned":0,
             "source_payload_bytes":0,"source_files":0,"status":"entered"}
    result["archive_work"] = trace
    def check():
        I.require(time.monotonic()<deadline,"ARCHIVE_10_SECOND_DEADLINE")
    def info(name,method):
        I.require(type(name) is str and 1<=len(name.encode("ascii"))<=128 and
                  not Path(name).is_absolute() and ".." not in Path(name).parts,"ARCHIVE_NAME")
        value = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
        value.compress_type,value.extra,value.comment = method,b"",b""
        return value
    try:
        bundle = io.BytesIO()
        with zipfile.ZipFile(bundle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=False) as z:
            names = sorted(set(freeze["files"])|{"SOURCE_FREEZE_V1.json"})
            for name in names:
                check()
                pin = freeze["files"].get(name)
                if pin is None:
                    p = SOURCE/name
                    pin = {"bytes":p.stat().st_size,"sha256":result["source_freeze_sha256"]}
                raw = I.read_bound(SOURCE/name,pin,result["io"],262144)
                trace["source_payload_bytes"] += len(raw)
                trace["source_files"] += 1
                I.require(trace["source_payload_bytes"]<=524288 and trace["source_files"]<=33,
                          "SOURCE_BUNDLE_PAYLOAD_CAP")
                z.writestr(info(name,zipfile.ZIP_DEFLATED),raw,compresslevel=9)
                check()
        source_raw = bundle.getvalue()
        I.require(len(source_raw)<=262144,"SOURCE_BUNDLE_WIRE_CAP")
        I.require(all("sha256" in p for p in result["artifacts"].values()),"ALL_RAW_IDENTITIES_REQUIRED")
        members = dict(result["artifacts"])
        members["SOURCE_BUNDLE.zip"] = I.identity(source_raw)
        freeze_raw = I.read_bound(SOURCE/"SOURCE_FREEZE_V1.json",
            {"bytes":(SOURCE/"SOURCE_FREEZE_V1.json").stat().st_size,
             "sha256":result["source_freeze_sha256"]},result["io"],65536)
        members["SOURCE_FREEZE_V1.json"] = I.identity(freeze_raw)
        manifest = I.encoded({"schema":"pft.joint76.retention64.archive-manifest.v1",
            "members":members,"self_manifest_excluded_from_members":True,
            "complete_native_arrays_retained":result["scientific_completed"],
            "all_observed_outputs_retained_including_gate_failures":result["inventory_complete"],
            "raw_inventory_complete":result["inventory_complete"],
            "partial_inventory_failures":[{"stage":e["stage"],"type":e["type"]} for e in result["errors"]
                if e["stage"]=="artifact_inventory" or e["stage"].startswith("artifact:")],
            "outer_receipt_is_external":True,"no_arrays_decoded_by_archiver":True})
        I.require(len(manifest)<=65536 and len(members)+1<=32,"ARCHIVE_MANIFEST_BOUND")
        total = sum(p["bytes"] for p in members.values())+len(manifest)
        I.require(total+10646<=TOTAL,"ARCHIVE_COMPLETE_SIZE_PRECHECK")
        with zipfile.ZipFile(out/"RESULTS_ARCHIVE.zip","x",compression=zipfile.ZIP_STORED,
                             allowZip64=False) as z:
            for name in sorted(result["artifacts"]):
                check()
                pin,raw = snapshot(out/name,LIMITS[name],result)
                trace["input_bytes_returned"] += len(raw)
                I.require(pin==result["artifacts"][name],"RAW_CHANGED_BEFORE_ARCHIVING")
                z.writestr(info(name,zipfile.ZIP_STORED),raw)
                trace["members_written"] += 1
                check()
            for name,raw in (("SOURCE_BUNDLE.zip",source_raw),("SOURCE_FREEZE_V1.json",freeze_raw),
                             ("ARCHIVE_MANIFEST.json",manifest)):
                check()
                z.writestr(info(name,zipfile.ZIP_STORED),raw)
                trace["members_written"] += 1
                check()
        check()
        pin,_ = snapshot(out/"RESULTS_ARCHIVE.zip",TOTAL,result)
        check()
        result["archive_identity"] = pin
        result["archive_manifest_identity"] = I.identity(manifest)
        trace["completed"],trace["status"] = 1,"completed"
    except BaseException as error:
        trace["status"],trace["error_type"] = "failed",type(error).__name__
        raise
    finally:
        trace["observed_wall_seconds"] = time.monotonic()-started
        trace["timing_scope"] = "archive stage, includes source bundle and archive hash; inside outer CPU/wall"


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs","inputs-sha256","freeze-sha256","out"):
        parser.add_argument("--"+name,required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = {"schema":"pft.joint76.retention64.outer.v1","status":"preparing","completed":False,
        "scientific_completed":False,"retention_gate_passed":False,"errors":[],"io":{},"artifacts":{},
        "inventory_complete":False,
        "automatic_retry":False,"source_freeze_sha256":args.freeze_sha256,
        "owned_output_created":False,"child_start_attempted":0,"child_handle_returned":0,
        "child_terminal_received":False,"terminal_unknown":False,
        "complete_child_cost_available":False,"observed_wait4_usage":None,
        "runtime":{"executable":sys.executable,"version":sys.version,"platform":sys.platform,
                   "isolated":sys.flags.isolated,"dont_write_bytecode":sys.dont_write_bytecode,
                   "machine":os.uname().machine},
        "scope":"one owned model child; input acquisition outside this source; no retries"}
    process = freeze = paths_pin = None
    stdout = stderr = None
    out,paths_file = Path(args.out).resolve(),Path(args.inputs).resolve()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started = None
    os.umask(0o077)
    def alarm(_signal,_frame):
        raise TimeoutError("OUTER_550_SECOND_WALL")
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(550)
    try:
        I.require(sys.platform.startswith("linux") and sys.flags.isolated==1 and sys.dont_write_bytecode,
                  "PARENT_RUNTIME_FLAGS")
        I.require(out!=SOURCE and SOURCE not in out.parents and out!=paths_file and
                  out not in paths_file.parents,"OWNED_OUTPUT_SEPARATE")
        result["parent_limits"] = constrain()
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        result["owned_output_created"] = True
        freeze = I.read_freeze(SOURCE,args.freeze_sha256,result["io"])
        result["source_before"] = I.verify_sources(SOURCE,freeze,result["io"])
        protocol = I.parse(I.read_bound(SOURCE/"PROTOCOL_V1.json",freeze["files"]["PROTOCOL_V1.json"],
                                       result["io"],65536))
        I.require(protocol["schema"]=="pft.joint76.retention64.protocol.v1" and
                  protocol["limits"]["forwards"]==128 and protocol["assets"]==I.ASSETS,"PARENT_PROTOCOL")
        result["protocol"] = protocol
        paths_pin = {"bytes":paths_file.stat().st_size,"sha256":args.inputs_sha256}
        raw_paths = I.read_bound(paths_file,paths_pin,result["io"],65536)
        result["input_paths_identity"] = I.identity(raw_paths)
        path_map = I.parse(raw_paths)
        I.require(set(path_map)==set(I.ASSETS),"PARENT_ASSET_PATHS")
        result["argv"] = [sys.executable,"-I","-B",str(SOURCE/"retention64_driver.py"),
            "--inputs",str(paths_file),"--inputs-sha256",args.inputs_sha256,
            "--freeze-sha256",args.freeze_sha256,"--out",str(out/"science")]
        I.write_bound(out/"INTENT.json",{"schema":"pft.joint76.retention64.intent.v1",
            "argv":result["argv"],"source_freeze_sha256":args.freeze_sha256,
            "source_before":result["source_before"],"input_paths_identity":result["input_paths_identity"],
            "candidate":I.ASSETS["candidate_rows"],"fixed_new_prefix_count":64,"forwards":128,
            "positions_cap":4096,"automatic_retry":False,"created_before_child":True},
            result["io"],32768)
        stdout=(out/"retention.stdout").open("xb")
        stderr=(out/"retention.stderr").open("xb")
        child_started=time.monotonic()
        result["child_start_attempted"]=1
        process=subprocess.Popen(result["argv"],cwd=SOURCE,stdin=subprocess.DEVNULL,
            stdout=stdout,stderr=stderr,start_new_session=True,close_fds=True)
        result["child_handle_returned"]=1
        result["owned_child_pid"]=process.pid
        result["wait4_attempted"]=result["wait4_returned"]=0
        deadline=child_started+480
        while True:
            I.require(result["wait4_attempted"]<12000,"POLL_CAP")
            I.require(time.monotonic()<deadline,"CHILD_480_SECOND_WALL")
            result["wait4_attempted"]+=1
            waited=os.wait4(process.pid,os.WNOHANG)
            result["wait4_returned"]+=1
            terminal=observe_terminal(process,result,waited,"normal_poll")
            I.require(time.monotonic()<deadline,"LATE_CHILD_TERMINAL")
            scan(out,result,False)
            if terminal:
                break
            time.sleep(min(0.05,max(0,deadline-time.monotonic())))
        I.require(result["child_exit_code"]==0,"CHILD_EXIT")
    except BaseException as error:
        fail(result,"run",error)

    finally:
        try:
            cleanup_child(process,result)
        except BaseException as error:
            fail(result,"cleanup",error)
            result["terminal_unknown"]=process is not None and not result["child_terminal_received"]
        result["cleanup_errors"]=result.get("cleanup_errors",[])
        for name,stream in (("stdout",stdout),("stderr",stderr)):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as error:
                    fail(result,"close_"+name,error)
        child_wall=0.0 if child_started is None else time.monotonic()-child_started
        try:
            finalize_cost(process,result,before,resource.getrusage(resource.RUSAGE_CHILDREN),child_wall)
        except BaseException as error:
            fail(result,"finalize_child_cost",error)
            result.update(complete_child_cost_available=False,whole_child_tree_cpu_seconds=None,
                          waited_process_peak_rss_kib=None)
        if result["child_start_attempted"] and not result["child_handle_returned"]:
            result.update(terminal_unknown=True,complete_child_cost_available=False,
                whole_child_tree_cpu_seconds=None,waited_process_peak_rss_kib=None,
                partial_child_work_may_be_unknown=True,
                no_handle_scope="Popen attempted without returned handle; child work is not assumed zero")
        elif not result["child_start_attempted"]:
            result.update(complete_child_cost_available=True,whole_child_tree_cpu_seconds=0.0,
                          waited_process_peak_rss_kib=None,child_not_started=True)
        if freeze is not None:
            try:
                result["source_after"]=I.verify_sources(SOURCE,freeze,result["io"])
                I.read_freeze(SOURCE,args.freeze_sha256,result["io"])
                I.require(result["source_after"]==result["source_before"],"PARENT_SOURCE_AFTER")
            except BaseException as error:
                fail(result,"source_after",error)
        if paths_pin is not None:
            try:
                result["input_paths_after"]=I.identity(I.read_bound(paths_file,paths_pin,result["io"],65536))
            except BaseException as error:
                fail(result,"path_manifest_after",error)
        if result["owned_output_created"]:
            try:
                result["artifacts"]=scan(out,result,True)
            except BaseException as error:
                fail(result,"artifact_inventory",error)
            child_pin=result["artifacts"].get("science/RETENTION64_RESULTS.json",{})
            if "sha256" in child_pin:
                try:
                    pin,raw=snapshot(out/"science/RETENTION64_RESULTS.json",1048576,result)
                    I.require(pin==child_pin,"CHILD_SECOND_READ_IDENTITY")
                    result["child_result_identity"]=pin
                    check_child(result,raw)
                except BaseException as error:
                    fail(result,"child_result",error)
            if freeze is not None and not result["terminal_unknown"]:
                try:
                    archive_all(out,freeze,result)
                except BaseException as error:
                    fail(result,"archive",error)
        result["completed"]=(not result["errors"] and not result["cleanup_errors"] and
            result["child_terminal_received"] and result.get("child_exit_code")==0 and
            result["scientific_completed"] and result["inventory_complete"] and result["complete_child_cost_available"] and
            not result["terminal_unknown"] and result.get("archive_work",{}).get("completed")==1)
        if time.monotonic()-started>=550:
            result["completed"]=False
            result["errors"].append({"stage":"terminal_wall","type":"TimeoutError","message":"OUTER_LATE_TERMINAL"})
        result["status"]=("accepted_scientific_terminal" if result["completed"] else
                          "terminal_unknown" if result["terminal_unknown"] else "failed")
        result["budget_scope"]={
            "raw_files":"per-file and aggregate observed every <=50ms; transient excess is retained and rejected",
            "kernel_fsize":"32MiB per regular file",
            "archive":"ZIP_STORED <=30MiB including all raw outputs and complete source bundle",
            "external_receipt":"<=262144 bytes, separate from archive; archive+receipt <=32MiB",
            "parent_wall":"550s from outer entry, includes source checks, child, owned cleanup and archive",
            "transport":"separate normal provider prefetch <=30s; no acquisition is performed here"}
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result["parent_cost_before_receipt"]={"wall_seconds":time.monotonic()-started,
            "cpu_user_seconds":usage.ru_utime,"cpu_system_seconds":usage.ru_stime,
            "peak_rss_kib":usage.ru_maxrss,
            "scope":"self CPU includes startup, excludes final serialization/output; child wait4 cost separate"}
        try:
            raw=I.encoded(result)
            I.require(len(raw)<=RECEIPT_CAP,"OUTER_RECEIPT_CAP")
            I.require(result["owned_output_created"],"NO_OWNED_OUTPUT")
            I.write_bound(out/"OUTER_RECEIPT.json",result,result["io"],RECEIPT_CAP)
        except BaseException as error:
            fail(result,"receipt_write",error)
            result["completed"]=False
            result["status"]="failed_receipt_publication"
        raw=I.encoded(result)
        if len(raw)>RECEIPT_CAP:
            raw=I.encoded({"schema":result["schema"],"completed":False,"status":"receipt_over_cap",
                "full_receipt_identity":I.identity(raw),"terminal_unknown":result["terminal_unknown"],
                "child_terminal_received":result["child_terminal_received"],
                "full_receipt_not_available_on_stdout":True,"errors":result["errors"][:8]})
            result["completed"]=False
        I.require(len(raw)<=RECEIPT_CAP,"FINAL_OUTER_STDOUT_CAP")
        sys.stdout.write(raw.decode())
        sys.stdout.flush()
        signal.alarm(0)
    return 0 if result["completed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
