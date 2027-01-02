"""Single fresh-child saved-input symmetry audit. No training or field edits.
This file is source only until Root binds the normal private-input route.
"""
import os,sys,time,signal,resource
START=time.monotonic()
EXECUTION_ID="wsp-bd719729-fixed-field-saved-symmetry-v1"
SCHEMA="hepta.fixed-field.saved-symmetry-owner.v1"
WORK_SECONDS=30
SUCCESS_SECONDS=40
ALARM_SECONDS=45
MIB=1<<20

def need(value,code):
    if not value: raise ValueError(code)

def hard_exit(signum,frame):
    os._exit(124 if signum==signal.SIGALRM else 152)

def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind)
    hard=hard if b==resource.RLIM_INFINITY else min(b,hard)
    soft=soft if a==resource.RLIM_INFINITY else min(a,soft)
    resource.setrlimit(kind,(min(soft,hard),hard))
    return list(resource.getrlimit(kind))

def resources():
    signal.signal(signal.SIGALRM,hard_exit)
    signal.signal(signal.SIGXCPU,hard_exit)
    signal.setitimer(signal.ITIMER_REAL,ALARM_SECONDS)
    result={"CPU":lower(resource.RLIMIT_CPU,20,22),
       "AS":lower(resource.RLIMIT_AS,512*MIB,512*MIB),
       "FSIZE":lower(resource.RLIMIT_FSIZE,4*MIB,4*MIB),
       "NOFILE":lower(resource.RLIMIT_NOFILE,64,64),
       "CORE":lower(resource.RLIMIT_CORE,0,0)}
    cpus=os.sched_getaffinity(0)
    need(bool(cpus),"NONEMPTY_AFFINITY")
    os.sched_setaffinity(0,{min(cpus)})
    nice=os.nice(0)
    if nice<15: os.nice(15-nice)
    return {"rlimits":result,"affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.nice(0),"child_only":True,"cgroup_enforced":False}

def main():
    limits=resources()
    import ast,collections,encodings.cp437,fractions,gzip,hashlib,io,json,math
    import pathlib,stat,struct,traceback,types,zipfile,zlib
    from fractions import Fraction
    root=pathlib.Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    work=pathlib.Path.cwd()
    entry_path=pathlib.Path(__file__).resolve()
    out=work/"actual_once"
    names=("TRAINING_STAGE_A.private.zip","SYMMETRY_MODULES.zip","PROTOCOL.json",
           "SOURCE_FREEZE.json","SOURCE_REVIEW.json","ROOT_ADMISSION.json")
    owner_counts={"target_dispatch_attempts":0,"target_dispatch_completed":0,
       "record_write_attempts":0,"record_write_completed":0,
       "record_bytes_durable":0,"new_candidates":0,"model_calls":0,
       "filter_calls":0,"consumer_calls":0,"solver_calls":0,
       "training_calls":0,"RNG_calls":0,"module_compile_attempts":0,"module_compile_completed":0}
    files={}; before=None;runtime_before=None; B=None; returned=False;entry_raw=None
    signal.setitimer(signal.ITIMER_REAL,max(.001,ALARM_SECONDS-(time.monotonic()-START)))

    def digest(raw):
        return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

    def read(path,maximum=4*MIB):
        path=pathlib.Path(path)
        need(path.is_absolute() and ".." not in path.parts,"ABSOLUTE_FILE")
        for p in (path,*path.parents): need(not p.is_symlink(),"NO_SYMLINK")
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            a=os.fstat(fd)
            need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=maximum,
                 "REGULAR_BOUNDED_SINGLE_LINK")
            chunks=[];left=a.st_size
            while left:
                block=os.read(fd,min(left,1<<20));need(bool(block),"SHORT_READ")
                chunks.append(block);left-=len(block)
            need(os.read(fd,1)==b"","FILE_GREW")
            b=os.fstat(fd);c=path.lstat()
            fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
            need(all(getattr(a,k)==getattr(b,k)==getattr(c,k) for k in fields),"STABLE_FILE")
            return b"".join(chunks)
        finally: os.close(fd)

    def load(raw):
        need(type(raw) is bytes and len(raw)<=4*MIB,"BOUNDED_JSON")
        def pairs(items):
            d={}
            for k,v in items: need(k not in d,"DUPLICATE_KEY");d[k]=v
            return d
        def bad(x): raise ValueError("NONFINITE_JSON_"+x)
        return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

    def ready(x):
        if type(x) is Fraction:
            need(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=16384,"RATIONAL_OUTPUT_BITS")
            return {"numerator_hex":format(x.numerator,"x"),"denominator_hex":format(x.denominator,"x")}
        if type(x) is dict:
            need(all(type(k) is str for k in x),"STRING_JSON_KEYS")
            return {k:ready(v) for k,v in x.items()}
        if type(x) in (tuple,list): return [ready(v) for v in x]
        need(x is None or type(x) in (bool,int,float,str),"OUTPUT_JSON_TYPE")
        if type(x) is int: need(abs(x).bit_length()<=16384,"INTEGER_OUTPUT_BITS")
        return x

    def wire(x):
        return (json.dumps(ready(x),sort_keys=True,separators=(",",":"),
                           allow_nan=False,ensure_ascii=False)+"\n").encode()

    def fsync_dir(path):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)

    def save(path,raw,maximum=4*MIB):
        need(type(raw) is bytes and len(raw)<=maximum,"WRITE_SIZE")
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            offset=0
            while offset<len(raw):
                n=os.write(fd,raw[offset:]);need(n>0,"WRITE_PROGRESS");offset+=n
            os.fsync(fd)
        finally: os.close(fd)
        fsync_dir(path.parent)
        need(read(path,maximum)==raw,"WRITE_READBACK")
        return digest(raw)

    def inventory():
        items={};total=0
        for p in sorted(out.iterdir()):
            need(p.is_file() and not p.is_symlink(),"FLAT_OUTPUT_NAMESPACE")
            d=digest(read(p));items[p.name]=d;total+=d["bytes"]
        need(len(items)<=24 and total<=12*MIB,"WHOLE_RAW_OUTPUT_CAP")
        return {"files":items,"total_bytes":total}

    def runtime():
        mapping={}
        for name,module in sorted(sys.modules.copy().items()):
            if name=="__main__" or name=="_saved_symmetry" or name.startswith("_saved_symmetry."): continue
            f=getattr(module,"__file__",None)
            if f is None:
                spec=getattr(module,"__spec__",None)
                need(getattr(spec,"origin",None) in (None,"built-in","frozen"),"UNKNOWN_RUNTIME_ORIGIN")
                continue
            p=pathlib.Path(f).resolve()
            mapping[str(p)]=digest(read(p,32*MIB))
        exe=pathlib.Path(sys.executable).resolve()
        return {"python_executable":str(exe),"python_binary":digest(read(exe,32*MIB)),
                "python_version":sys.version,"implementation":sys.implementation.name,
                "module_files":mapping,"full_runtime_image_byte_identity_claimed":False}

    def snapshot_inputs():
        need(root.is_absolute() and root.is_dir() and not root.is_symlink(),"PRIVATE_INPUT_ROOT")
        need({p.name for p in root.iterdir()}==set(names),"EXACT_SIX_PRIVATE_INPUTS")
        return {n:read(root/n) for n in names}

    def emit(table,value):
        need(table in ("Q_PAIRS","REP_PAIRS","GUARD_PAIRS","REP_SUMMARIES"),"FIXED_TABLE")
        if time.monotonic()>=START+WORK_SECONDS: raise TimeoutError("WORK_DEADLINE")
        body=wire(value)
        need(len(body)<=128<<10,"RECORD_SIZE")
        owner_counts["record_write_attempts"]+=1
        if table not in files:
            p=out/(table+".private.jsonl")
            fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            files[table]={"fd":fd,"path":p,"bytes":0,"completed":0}
            fsync_dir(out)
        item=files[table]
        need(item["bytes"]+len(body)<=4*MIB and
             owner_counts["record_bytes_durable"]+len(body)<=10*MIB,"TABLE_CAP")
        offset=0
        while offset<len(body):
            n=os.write(item["fd"],body[offset:]);need(n>0,"RECORD_WRITE_PROGRESS");offset+=n
        os.fsync(item["fd"])
        item["bytes"]+=len(body);item["completed"]+=1
        owner_counts["record_write_completed"]+=1
        owner_counts["record_bytes_durable"]+=len(body)

    out.mkdir(mode=0o700,exist_ok=False);fsync_dir(work)
    for table in ("Q_PAIRS","REP_PAIRS","GUARD_PAIRS","REP_SUMMARIES"):
        p=out/(table+".private.jsonl")
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        files[table]={"fd":fd,"path":p,"bytes":0,"completed":0}
        os.fsync(fd)
    fsync_dir(out)
    save(out/"INTENT.private.json",wire({"schema":SCHEMA+".intent","execution_id":EXECUTION_ID,
         "pid":os.getpid(),"resources":limits,"source_only_until_bindings_pass":True,
         "no_automatic_retry":True,"source_runtime_metadata_started":True,"counts":owner_counts}))
    intended_exit=1; result=None;error=None
    try:
        before=snapshot_inputs()
        freeze=load(before["SOURCE_FREEZE.json"]);protocol=load(before["PROTOCOL.json"])
        review=load(before["SOURCE_REVIEW.json"]);admission=load(before["ROOT_ADMISSION.json"])
        freeze_sha=digest(before["SOURCE_FREEZE.json"])["sha256"]
        entry_raw=read(entry_path)
        entry=digest(entry_raw)
        need(freeze["schema"]=="hepta.fixed-field.saved-symmetry-source-freeze.v1"
             and freeze["execution_id"]==EXECUTION_ID and freeze["entry"]==entry,"FROZEN_ENTRY")
        need(digest(before["PROTOCOL.json"])==freeze["protocol"]
             and digest(before["SYMMETRY_MODULES.zip"])==freeze["module_archive"],"FROZEN_CONTROL")
        need(digest(before["TRAINING_STAGE_A.private.zip"])==freeze["original_archive"]
             =={"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"},"ORIGINAL_ARCHIVE")
        need(review["schema"]=="hepta.fixed-field.saved-symmetry-source-review.v1"
             and review["review_pass"] is True and review["source_freeze_sha256"]==freeze_sha
             and review["entry_source_sha256"]==entry["sha256"],"SOURCE_REVIEW")
        need(admission["schema"]=="hepta.fixed-field.saved-symmetry-admission.v1"
             and admission["execution_id"]==EXECUTION_ID and admission["scientific_execution_admitted"] is True
             and admission["source_freeze_sha256"]==freeze_sha
             and admission["source_review_sha256"]==digest(before["SOURCE_REVIEW.json"])["sha256"]
             and admission["entry_source_sha256"]==entry["sha256"]
             and admission["normal_private60_hard_owner_bound"] is True,"ROOT_BOUND_ADMISSION")
        need(protocol["execution_id"]==EXECUTION_ID and protocol["resources"]=={
             "affinity_count":1,"nice_minimum":15,"cpu_soft_seconds":20,"cpu_hard_seconds":22,
             "address_space_bytes":512*MIB,"work_seconds":30,"success_seconds":40,
             "alarm_exit_seconds":45,"provider_wall_seconds":60},"FIXED_RESOURCES")
        attestation_path=pathlib.Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
        attestation_raw=read(attestation_path);attestation=load(attestation_raw)
        need(attestation["schema"]=="hepta-colab-private-input-attestation-v1"
             and attestation["router_binding"]["task_id"]==EXECUTION_ID
             and attestation["all_file_bytes_verified_before_child"] is True
             and attestation["input_root"]==str(root),"NORMAL_PRIVATE_TRANSPORT")
        expected_rows={row["name"]:{"bytes":row["bytes"],"sha256":row["sha256"]}
                       for row in attestation["files"]}
        need(len(attestation["files"])==len(names) and len(expected_rows)==len(names) and expected_rows=={n:digest(v) for n,v in before.items()},
             "ACTUAL_INPUT_ATTESTATION")
        runtime_before=runtime()
        need(runtime_before["implementation"]=="cpython"
             and runtime_before["python_binary"]==admission["python_binary"]
             and runtime_before["python_version"]==admission["python_version"],"ADMITTED_PYTHON_BYTES")
        need(not any(n=="numpy" or n.startswith(("numpy.","torch","scipy")) for n in sys.modules),
             "NO_NUMERIC_ARRAY_LIBRARY")
        module_bytes={}
        with zipfile.ZipFile(io.BytesIO(before["SYMMETRY_MODULES.zip"])) as z:
            need(not z.comment and len(z.infolist())==4,"FOUR_SOURCE_MEMBERS")
            for info in z.infolist():
                n=info.filename
                need(n in freeze["modules"] and n not in module_bytes and not info.is_dir()
                     and not info.flag_bits&1 and stat.S_ISREG(info.external_attr>>16)
                     and info.file_size<=64<<10,"FROZEN_REGULAR_SOURCE")
                raw=z.read(info);need(digest(raw)==freeze["modules"][n],"MODULE_BYTES")
                module_bytes[n]=raw
        need(set(module_bytes)=={"__init__.py","bounded_io.py","input_adapter.py","symmetry_core.py"},
             "EXACT_MODULE_CLOSURE")
        save(out/"BOUND_INPUTS.private.json",wire({"files":expected_rows,"source_freeze_sha256":freeze_sha,
             "source_review_sha256":admission["source_review_sha256"],"entry":entry,
             "modules":freeze["modules"],"original_archive":freeze["original_archive"]}))
        save(out/"RUNTIME_BEFORE.private.json",wire(runtime_before))
        save(out/"TRANSPORT_ATTESTATION.private.json",attestation_raw)
        package=types.ModuleType("_saved_symmetry");package.__path__=[]
        package.__package__="_saved_symmetry";sys.modules["_saved_symmetry"]=package
        for short in ("__init__","bounded_io","input_adapter","symmetry_core"):
            name="_saved_symmetry" if short=="__init__" else "_saved_symmetry."+short
            module=package if short=="__init__" else types.ModuleType(name)
            module.__package__="_saved_symmetry";module.__file__="<frozen-symmetry:"+short+">"
            sys.modules[name]=module
            if short!="__init__":setattr(package,short,module)
            owner_counts["module_compile_attempts"]+=1
            code=compile(module_bytes[short+".py"],module.__file__,"exec")
            exec(code,module.__dict__)
            owner_counts["module_compile_completed"]+=1
        B=sys.modules["_saved_symmetry.bounded_io"]
        B.WORK_DEADLINE=START+WORK_SECONDS
        need(not B.COUNTS,"FRESH_MODULE_COUNTERS")
        owner_counts["target_dispatch_attempts"]+=1
        result=sys.modules["_saved_symmetry.symmetry_core"].audit(before["TRAINING_STAGE_A.private.zip"],emit)
        owner_counts["target_dispatch_completed"]+=1;returned=True
        need(owner_counts["record_write_completed"]==1286 and
             {k:v["completed"] for k,v in files.items()}==
             {"Q_PAIRS":192,"REP_PAIRS":384,"GUARD_PAIRS":708,"REP_SUMMARIES":2},"RECORD_COMPLETENESS")
        save(out/"RESULT.private.json",wire(result))
        intended_exit=0
    except Exception as exc:
        error={"type":type(exc).__name__,"message":str(exc)[:2000],
               "traceback":traceback.format_exc(limit=12)[-12000:]}
        save(out/"FAILURE.private.json",wire({"schema":SCHEMA+".failure","error":error,
             "owner_counts":owner_counts,"target_counts":dict(B.COUNTS) if B else None,
             "returned":returned,"partial_prefix_preserved":True}))
    finally:
        for item in files.values(): os.fsync(item["fd"]);os.close(item["fd"])

    postcheck=False
    try:
        runtime_after=runtime()
        save(out/"RUNTIME_AFTER.private.json",wire(runtime_after))
        previous=runtime_before["module_files"] if runtime_before is not None else {}
        current=runtime_after["module_files"]
        runtime_diff={"before_bound":runtime_before is not None,
            "equal":runtime_before==runtime_after if runtime_before is not None else None,
            "added_module_files":{k:current[k] for k in current.keys()-previous.keys()},
            "removed_module_files":{k:previous[k] for k in previous.keys()-current.keys()},
            "changed_module_files":{k:{"before":previous[k],"after":current[k]}
                for k in previous.keys()&current.keys() if previous[k]!=current[k]},
            "header_before":{k:v for k,v in runtime_before.items() if k!="module_files"}
                if runtime_before is not None else None,
            "header_after":{k:v for k,v in runtime_after.items() if k!="module_files"},
            "__main___excluded_from_module_walk_and_checked_as_entry_separately":True}
        save(out/"RUNTIME_DIFF.private.json",wire(runtime_diff))
        entry_after=read(entry_path)
        save(out/"ENTRY_AFTER.private.py",entry_after)
        save(out/"ENTRY_DIFF.private.json",wire({
            "before_bound":entry_raw is not None,
            "before":digest(entry_raw) if entry_raw is not None else None,
            "after":digest(entry_after),
            "raw_bytes_equal":entry_raw==entry_after if entry_raw is not None else None}))
        after=snapshot_inputs() if before is not None else None
        need(runtime_before is not None and entry_raw is not None and before is not None,
             "BEFORE_BINDINGS_REQUIRED_FOR_POSTCHECK")
        need(before==after,"ALL_SIX_INPUT_BYTES_UNCHANGED")
        need(runtime_before==runtime_after,"OBSERVED_RUNTIME_FILES_UNCHANGED")
        need(entry_after==entry_raw,"ENTRY_SOURCE_BYTES_UNCHANGED")
        need(time.monotonic()-START<SUCCESS_SECONDS,"POSTCHECK_WITHIN_SUCCESS_WINDOW")
        postcheck=True
    except Exception as exc:
        intended_exit=1
        save(out/"POSTCHECK_FAILURE.private.json",wire({"type":type(exc).__name__,
             "message":str(exc)[:2000],"counts":owner_counts}))
    terminal={"schema":SCHEMA+".terminal","execution_id":EXECUTION_ID,
       "internal_intended_exit":intended_exit,"target_returned":returned,
       "owner_counts":owner_counts,"target_counts":dict(B.COUNTS) if B else None,
       "postcheck_pass":postcheck,"elapsed_before_terminal_write":time.monotonic()-START,
       "process_CPU_before_terminal_write":time.process_time(),
       "final_archive_status":"NOT_YET_ATTEMPTED","external_terminal_required":True,
       "process_exit_or_provider_success_claimed":False}
    save(out/"TERMINAL.private.json",wire(terminal))
    before_manifest=inventory()
    save(out/"EVIDENCE_MANIFEST.private.json",wire({"schema":SCHEMA+".manifest",
         "covers":before_manifest,"self_excluded":True,
         "archive_summary_and_external_receipts_are_outside_actual_once":True}))
    final_inventory=inventory()
    archive_desc=None;pack_error=None
    try:
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED,
                             compresslevel=1,allowZip64=False) as z:
            rows=[("actual_once/"+name,read(out/name)) for name in final_inventory["files"]]
            if before is not None: rows += [("inputs/"+name,raw) for name,raw in before.items()]
            if entry_raw is not None: rows += [("source/run_once.py",entry_raw)]
            need(len(rows)<=32 and sum(len(raw) for _,raw in rows)<=16*MIB,"ARCHIVE_EXPANDED_CAP")
            for name,raw in rows:
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
                info.external_attr=(stat.S_IFREG|0o600)<<16
                info.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(info,raw)
                need(buffer.tell()<=4*MIB-65536,"ARCHIVE_CAP_WITH_DIRECTORY_RESERVE")
        packed=buffer.getvalue()
        need(len(packed)<=4*MIB,"ARCHIVE_FINAL_CAP")
        with zipfile.ZipFile(io.BytesIO(packed)) as z:
            need(z.testzip() is None,"ARCHIVE_CRC_READBACK")
            need({i.filename:digest(z.read(i)) for i in z.infolist()}==
                 {name:digest(raw) for name,raw in rows},"ARCHIVE_ALL_MEMBER_READBACK")
        archive_desc=save(work/"SYMMETRY_COMPLETE.private.zip",packed)
    except Exception as exc:
        intended_exit=1;pack_error={"type":type(exc).__name__,"message":str(exc)[:2000]}
    summary={"schema":SCHEMA+".summary","execution_id":EXECUTION_ID,
       "internal_intended_exit":intended_exit,"target_returned":returned,
       "owner_counts":owner_counts,"archive":archive_desc,"packaging_error":pack_error,
       "raw_inventory":final_inventory,"raw_prefix_preserved":True,
       "elapsed_before_summary_write":time.monotonic()-START,
       "external_authoritative_terminal_required":True,"no_retry":True}
    if time.monotonic()-START>=SUCCESS_SECONDS: summary["internal_intended_exit"]=intended_exit=1
    save(work/"SYMMETRY_SUMMARY.json",wire(summary),maximum=65536)
    fsync_dir(work)
    need(inventory()==final_inventory,"FINAL_RAW_TREE_UNCHANGED")
    need(time.monotonic()-START<SUCCESS_SECONDS,"FINAL_SUCCESS_WINDOW")
    print(json.dumps({"execution_id":EXECUTION_ID,"internal_intended_exit":intended_exit,
          "target_returned":returned,"records_completed":owner_counts["record_write_completed"],
          "archive":archive_desc,"elapsed_after_all_fsync":time.monotonic()-START},
          sort_keys=True,separators=(",",":")),flush=True)
    return intended_exit

if __name__=="__main__":
    sys.exit(main())
