"""Root-admitted one-shot stdlib component runner; no automatic retry."""
import os, sys, json, hashlib, stat, time, signal, resource, traceback, zipfile
from pathlib import Path
EXECUTION_ID="wsp-bd719729-ndu-moment-control-finite-v2"
ROOT=Path(__file__).resolve().parent.parent
SUCCESS_WALL,ALARM_TRIGGER_WALL=60.0,65.0
CPU_SOFT,CPU_HARD=45,46
AS_LIMIT=256*1024*1024
ONE_FILE_LIMIT=8*1024*1024
TREE_LIMIT=32*1024*1024
ARCHIVE_LIMIT=8*1024*1024
START=time.monotonic()
COUNTS={}
IO={"read_attempts":0,"read_completed":0,"bytes_read_completed":0,
    "new_file_write_attempts":0,"new_file_write_completed":0,
    "record_write_attempts":0,"record_write_completed":0,"record_bytes_completed":0}
OUT=ROOT/"actual_once"
def require(condition,code):
    if not condition: raise RuntimeError(code)
def alarm_handler(signum,frame):
    if signum==signal.SIGALRM:
        # A CPython-delivered alarm is not an independent OS watchdog.
        # Immediate exit avoids re-entering the caught failure/fsync path.
        os._exit(124)
    raise TimeoutError("FIXED_RESOURCE_DEADLINE")
def tick():
    require(time.monotonic()-START<=55.0,"STOP_NEW_NUMERICAL_WORK")
    require(time.process_time()<=CPU_SOFT,"CPU_SUCCESS_LIMIT")
def raw_read(path,maximum=1024*1024):
    IO["read_attempts"]+=1
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_size<=maximum,"BOUND_REGULAR_INPUT")
        parts=[];remaining=s.st_size
        while remaining:
            b=os.read(fd,min(65536,remaining));require(bool(b),"SHORT_INPUT_READ")
            parts.append(b);remaining-=len(b)
        require(os.read(fd,1)==b"","INPUT_GREW")
        now=os.fstat(fd)
        require((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==
                (now.st_dev,now.st_ino,now.st_size,now.st_mtime_ns,now.st_ctime_ns),
                "INPUT_CHANGED_DURING_READ")
        data=b"".join(parts)
    finally: os.close(fd)
    IO["read_completed"]+=1;IO["bytes_read_completed"]+=len(data)
    return data
def sha(data): return hashlib.sha256(data).hexdigest()
def json_bytes(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n").encode()
def write_new(path,data):
    require(len(data)<=ONE_FILE_LIMIT,"SINGLE_FILE_LIMIT")
    IO["new_file_write_attempts"]+=1
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(data)
        while view:
            n=os.write(fd,view);require(n>0,"SHORT_OUTPUT_WRITE");view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    IO["new_file_write_completed"]+=1
def descriptor(path):
    data=raw_read(path,ONE_FILE_LIMIT)
    return {"path":path.name,"bytes":len(data),"sha256":sha(data)}
def checked_json(path,expected_sha,maximum=1024*1024):
    data=raw_read(path,maximum)
    require(sha(data)==expected_sha,"JSON_IDENTITY:"+str(path))
    return json.loads(data)
def bound_source_files(freeze):
    result=[]
    require(freeze.get("schema")=="hepta.ndu-moment-control.source-freeze.v1","SOURCE_FREEZE_SCHEMA")
    for item in freeze["bindings"]:
        rel=Path(item["path"])
        require(not rel.is_absolute() and ".." not in rel.parts,"RELATIVE_SOURCE_PATH")
        raw=raw_read(ROOT/rel)
        require(len(raw)==item["bytes"] and sha(raw)==item["sha256"],"SOURCE_IDENTITY:"+str(rel))
        result.append({"path":item["path"],"bytes":len(raw),"sha256":sha(raw)})
    return result
def resource_setup():
    signal.signal(signal.SIGALRM,alarm_handler);signal.signal(signal.SIGXCPU,alarm_handler)
    resource.setrlimit(resource.RLIMIT_CPU,(CPU_SOFT,CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS,(AS_LIMIT,AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE,(ONE_FILE_LIMIT,ONE_FILE_LIMIT))
    signal.setitimer(signal.ITIMER_REAL,max(0.001,ALARM_TRIGGER_WALL-(time.monotonic()-START)))
    allowed=sorted(os.sched_getaffinity(0));require(bool(allowed),"NO_ALLOWED_CPU")
    os.sched_setaffinity(0,{allowed[0]})
    return allowed[0]
def output_inventory():
    entries=[]
    for p in sorted(OUT.iterdir(),key=lambda x:x.name):
        s=p.lstat()
        require(stat.S_ISREG(s.st_mode) and not p.is_symlink(),"OUTPUT_NAMESPACE")
        require(s.st_size<=ONE_FILE_LIMIT,"OUTPUT_SINGLE_FILE_CAP")
        entries.append((p,s.st_size))
    require(sum(n for _,n in entries)<=TREE_LIMIT,"FINAL_OUTPUT_TREE_CAP")
    return entries
def audit(event,args):
    if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.posix_spawn",
            "os.posix_spawnp","os.fork","os.forkpty"):
        raise RuntimeError("FORBIDDEN_NETWORK_OR_PROCESS")
    if event=="import" and args:
        name=str(args[0])
        if name.split(".")[0] in ("numpy","torch","scipy","requests","subprocess","socket") or \
           name=="urllib.request" or name.startswith("urllib.request.") or name=="http.client":
            raise RuntimeError("FORBIDDEN_FRAMEWORK_OR_NETWORK_IMPORT")

def main(admission_sha):
    status=1
    record_file=None
    owned_output=False
    cpu=resource_setup()
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode,"REQUIRE_PYTHON_I_B")
        require(sys.implementation.name=="cpython" and (3,12)<=sys.version_info[:2]<=(3,14),
                "FROZEN_PORTABLE_STDLIB_CONTRACT")
        require(sys.platform=="linux" and sys.byteorder=="little","LINUX_LITTLE_ENDIAN")
        adm=checked_json(ROOT/"ROOT_ADMISSION.json",admission_sha)
        require(adm.get("schema")=="hepta.ndu-moment-control.root-admission.v1" and
                adm.get("execution_id")==EXECUTION_ID and
                adm.get("scientific_execution_admitted") is True and
                adm.get("production_adoption_admitted") is False and
                adm.get("normal_route")=="COLAB_PUBLIC_ML" and
                adm.get("provider_external_wall_s")==90 and
                adm.get("runtime_policy")=="CPYTHON_3_12_TO_3_14_STDLIB_EXACT_INTEGER",
                "ROOT_SINGLE_EXECUTION_ADMISSION")
        freeze=checked_json(ROOT/"SOURCE_FREEZE.json",adm["source_freeze_sha256"])
        review=checked_json(ROOT/"INDEPENDENT_SOURCE_REVIEW.json",adm["source_review_sha256"])
        require(review.get("schema")=="hepta.ndu-moment-control.finite-source-review.v1" and
                review.get("review_pass") is True and
                review.get("source_freeze_sha256")==adm["source_freeze_sha256"] and
                review.get("fixed_cases_sha256")==adm["fixed_cases_sha256"],
                "INDEPENDENT_SOURCE_REVIEW")
        before=bound_source_files(freeze)
        cases=checked_json(ROOT/"FIXED_CASES.json",adm["fixed_cases_sha256"])
        require(cases.get("schema")=="hepta.ndu-moment-control.fixed-cases.v1","FIXED_CASES_SCHEMA")
        require(not OUT.exists(),"ACTUAL_ONCE_ALREADY_EXISTS")
        OUT.mkdir(mode=0o700)
        owned_output=True
        write_new(OUT/"INTENT.json",json_bytes({
            "schema":"hepta.ndu-moment-control.intent.v1","execution_id":EXECUTION_ID,
            "root_admission_sha256":admission_sha,"source_freeze_sha256":adm["source_freeze_sha256"],
            "fixed_cases_sha256":adm["fixed_cases_sha256"],"one_process":True,"retry":False,
            "scope":"Synthetic exact-arithmetic component, separate from original u512 16 inputs",
            "worker_limits":{"wall_success_s":60,"alarm_exit_trigger_s":65,
                             "alarm_is_independent_OS_watchdog":False,
                             "authoritative_provider_wall_s":90,"CPU_soft_hard_s":[45,46],
                             "AS_bytes":AS_LIMIT,"affinity":[cpu]},
            "provider_enforcement":"Must be established by the external normal-route record; not self-proven here"}))
        require("component_checks" not in sys.modules and "moment_region_bounds" not in sys.modules,
                "TARGET_MODULE_ALREADY_IMPORTED")
        for name in tuple(sys.modules):
            require(name.split(".")[0] not in ("numpy","torch","scipy","requests"),"FORBIDDEN_PREIMPORT")
        sys.addaudithook(audit)
        sys.path.insert(0,str(ROOT/"source"))
        import component_checks as checks
        import moment_region_bounds as original
        require(Path(checks.__file__).resolve()==ROOT/"source/component_checks.py" and
                Path(original.__file__).resolve()==ROOT/"source/moment_region_bounds.py","TARGET_MODULE_IDENTITY")
        key_paths={Path(sys.executable).resolve()}
        for name in ("fractions","math","decimal","_decimal","numbers","dataclasses","json","hashlib","zipfile"):
            module=sys.modules.get(name)
            location=getattr(module,"__file__",None)
            if location: key_paths.add(Path(location).resolve())
        keys=[]
        for p in sorted(key_paths,key=str):
            raw=raw_read(p,64*1024*1024)
            keys.append({"path":str(p),"bytes":len(raw),"sha256":sha(raw)})
        write_new(OUT/"RUNTIME_OBSERVATION.json",json_bytes({
            "python_version":list(sys.version_info[:3]),"sys_version":sys.version,"machine":os.uname().machine,
            "python_executable_nominal":sys.executable,"python_executable_real":str(Path(sys.executable).resolve()),
            "runtime_key_files":keys,"complete_stdlib_closure_claimed":False,
            "same_as_prior_ROG_or_Colab_claimed":False,"affinity":sorted(os.sched_getaffinity(0)),
            "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "HIA_native_calls":0,"explicit_math_cases_started":0}))
        fd=os.open(OUT/"RECORDS.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        record_file=os.fdopen(fd,"wb",buffering=0)
        def emit(record):
            tick()
            raw=json_bytes(record)
            require(len(raw)<=1024*1024,"SINGLE_RECORD_CAP")
            require(IO["record_bytes_completed"]+len(raw)<=ONE_FILE_LIMIT,"RECORD_FILE_CAP")
            IO["record_write_attempts"]+=1
            view=memoryview(raw)
            while view:
                n=record_file.write(view);require(n is not None and n>0,"SHORT_RECORD_WRITE");view=view[n:]
            os.fsync(record_file.fileno())
            IO["record_write_completed"]+=1;IO["record_bytes_completed"]+=len(raw)
        result=checks.run_fixed(cases,emit,tick,COUNTS)
        record_file.flush();os.fsync(record_file.fileno());record_file.close();record_file=None
        after=bound_source_files(freeze)
        require(before==after,"POST_SOURCE_BYTES_CHANGED")
        for item in keys:
            raw=raw_read(Path(item["path"]),64*1024*1024)
            require(len(raw)==item["bytes"] and sha(raw)==item["sha256"],"RUNTIME_KEY_CHANGED")
        result.update({"schema":"hepta.ndu-moment-control.result.v1","execution_id":EXECUTION_ID,
                       "source_bytes_unchanged":True,"observed_runtime_keys_unchanged":True,
                       "root_admission_sha256":admission_sha,
                       "source_freeze_sha256":adm["source_freeze_sha256"],
                       "fixed_cases_sha256":adm["fixed_cases_sha256"],
                       "runtime_observation":descriptor(OUT/"RUNTIME_OBSERVATION.json"),
                       "records":descriptor(OUT/"RECORDS.jsonl"),
                       "wall_prefix_s":time.monotonic()-START,
                       "CPU_from_process_start_s":time.process_time(),
                       "clock_origins_differ_do_not_add":True})
        write_new(OUT/"RESULT.json",json_bytes(result))
        members=[descriptor(p) for p,_ in output_inventory()]
        write_new(OUT/"ARTIFACT_MANIFEST.json",json_bytes({
            "schema":"hepta.ndu-moment-control.artifact-manifest.v1","members":members,
            "excludes_self_and_later_terminal":True}))
        output_inventory()
        require(time.monotonic()-START<=SUCCESS_WALL and time.process_time()<=CPU_SOFT,
                "SUCCESS_RESOURCE_LIMIT_BEFORE_TERMINAL")
        write_new(OUT/"TERMINAL.json",json_bytes({
            "status":"COMPONENT_COMPLETED_PENDING_FINAL_PACK_AND_EXTERNAL_EXIT",
            "counts":COUNTS,"io_snapshot":IO,
            "wall_prefix_s":time.monotonic()-START,"CPU_from_process_start_s":time.process_time(),
            "clock_origins_differ_do_not_add":True,
            "external_exit_still_required":True,"production_adoption_admitted":False}))

        entries=output_inventory()
        pack_entries=[(p,"actual/"+p.name) for p,_ in entries]
        pack_entries += [(ROOT/item["path"],"input/"+item["path"]) for item in freeze["bindings"]]
        pack_entries += [(ROOT/name,"input/"+name) for name in
                         ("SOURCE_FREEZE.json","ROOT_ADMISSION.json","INDEPENDENT_SOURCE_REVIEW.json")]
        require(len({name for _,name in pack_entries})==len(pack_entries),"PACK_MEMBER_UNIQUENESS")
        zip_members=[]
        expected_sources={item["path"]:item for item in freeze["bindings"]}
        for p,name in pack_entries:
            d=descriptor(p);d["path"]=name
            if name.startswith("input/"):
                rel=name[6:]
                if rel in expected_sources:
                    item=expected_sources[rel]
                    require(d["bytes"]==item["bytes"] and d["sha256"]==item["sha256"],
                            "PACK_BOUND_INPUT_IDENTITY")
            zip_members.append(d)
        archive=ROOT/"NDU_MOMENT_CONTROL_EVIDENCE.zip"
        with archive.open("xb") as target:
            with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for (p,name), expected in zip(pack_entries,zip_members):
                    raw=raw_read(p,ONE_FILE_LIMIT)
                    require(len(raw)==expected["bytes"] and sha(raw)==expected["sha256"],
                            "PACK_INPUT_CHANGED_AFTER_DESCRIPTOR")
                    info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                    info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
                    info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,raw)
                extra=json_bytes({"schema":"hepta.ndu-moment-control.zip-members.v1",
                                  "members":zip_members,"excludes_self":True,
                                  "member_timestamps_are_deterministic_metadata":True})
                info=zipfile.ZipInfo("ZIP_MEMBER_MANIFEST.json",date_time=(1980,1,1,0,0,0))
                info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
                info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,extra)
            target.flush();os.fsync(target.fileno())
        require(archive.stat().st_size<=ARCHIVE_LIMIT,"ARCHIVE_CAP")
        with zipfile.ZipFile(archive) as z:
            require(len(z.infolist())==len(zip_members)+1 and z.testzip() is None,"ZIP_CRC_NAMESPACE")
            for item in zip_members:
                raw=z.read(item["path"])
                require(len(raw)==item["bytes"] and sha(raw)==item["sha256"],"ZIP_RAW_MEMBER_READBACK")
            require(z.read("ZIP_MEMBER_MANIFEST.json")==extra,"ZIP_INTERNAL_MANIFEST_READBACK")
        arch=descriptor(archive)
        require(time.monotonic()-START<=SUCCESS_WALL and time.process_time()<=CPU_SOFT,
                "SUCCESS_RESOURCE_LIMIT_AFTER_PACK")
        write_new(ROOT/"PACKING_TERMINAL.json",json_bytes({
            "schema":"hepta.ndu-moment-control.packing-terminal.v1",
            "status":"COMPLETED_PENDING_AUTHORITATIVE_EXTERNAL_EXIT",
            "archive":arch,"original_member_count":len(zip_members),"ZIP_member_count":len(zip_members)+1,
            "zip_raw_member_and_CRC_pass":True,
            "wall_prefix_s":time.monotonic()-START,"CPU_from_process_start_s":time.process_time(),
            "clock_origins_differ_do_not_add":True,
            "io_accounting_scope":"tracked application reads/new-file writes/records; not every internal stdlib syscall",
            "counts":COUNTS,"io_snapshot":IO,"external_exit_still_required":True}))
        final_inventory=output_inventory()
        require(sum(n for _,n in final_inventory)+archive.stat().st_size+
                (ROOT/"PACKING_TERMINAL.json").stat().st_size<=TREE_LIMIT+ARCHIVE_LIMIT+ONE_FILE_LIMIT,
                "FINAL_RAW_ARCHIVE_TERMINAL_TOTAL")
        for directory in (OUT,ROOT):
            dfd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
            try: os.fsync(dfd)
            finally: os.close(dfd)
        require(time.monotonic()-START<=SUCCESS_WALL and time.process_time()<=CPU_SOFT,
                "FINAL_SUCCESS_RESOURCE_LIMIT")
        print(json.dumps({"status":"completed","archive":arch,
              "packing_terminal":descriptor(ROOT/"PACKING_TERMINAL.json"),
              "cases_completed":COUNTS.get("cases_completed"),"records_completed":COUNTS.get("records_completed"),
              "wall_prefix_after_fsync_s":time.monotonic()-START,
              "CPU_from_process_start_s":time.process_time(),
              "external_exit_still_required":True},sort_keys=True))
        status=0
    except BaseException as error:
        remaining=ALARM_TRIGGER_WALL-(time.monotonic()-START)
        if remaining<=0:
            os._exit(124)
        signal.setitimer(signal.ITIMER_REAL,max(0.001,remaining))
        failure={"schema":"hepta.ndu-moment-control.failure.v1","status":"FAILED",
                 "error_type":type(error).__name__,"error":str(error),
                 "traceback":traceback.format_exc()[-16000:],"counts_prefix":dict(COUNTS),
                 "io_prefix":dict(IO),"wall_prefix_s":time.monotonic()-START,
                 "CPU_from_process_start_s":time.process_time(),
                 "prefix_counters_are_not_completion_or_all_attempt_upper_bounds":True,
                 "automatic_retry":False,"overall_success":False}
        try:
            if record_file is not None:
                record_file.flush();os.fsync(record_file.fileno());record_file.close();record_file=None
            if owned_output and not (OUT/"FAILURE.json").exists():
                write_new(OUT/"FAILURE.json",json_bytes(failure))
                dfd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
                try: os.fsync(dfd)
                finally: os.close(dfd)
        except BaseException:
            pass
        print(json.dumps({"status":"failed","error_type":type(error).__name__,
                          "error":str(error),"counts_prefix":COUNTS},sort_keys=True))
    finally:
        if record_file is not None: record_file.close()
    return status

if __name__=="__main__":
    require(len(sys.argv)==2 and len(sys.argv[1])==64 and
            all(c in "0123456789abcdef" for c in sys.argv[1]),"ROOT_ADMISSION_SHA256_ARGUMENT")
    raise SystemExit(main(sys.argv[1]))
