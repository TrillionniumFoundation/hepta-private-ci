import hashlib, json, os, stat, sys, time
# Read-only inventory of the fixed original manifest and its ten exact aliases.
CACHE = "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home"
V16_SOURCE = "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1"
V16_RESULT = V16_SOURCE.rsplit("/",1)[0]+"/validation_run_v1/RESULT.json"
FAILURE = "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/RESULT.json"
FIXED = [
    ("v16_result",V16_RESULT,4740814,"e8c7ec7dd7b4eaa25925ef20bb49185c666533bb4c809aaf38f6641b0bd24348"),
    ("cli6_v6_failure",FAILURE,49350,"817aa1b86c3fa98d51b856ad7c5f806bc934b89af9f52f102061987bd9035fa8"),
    ("pairs",V16_SOURCE+"/CACHE_LINK_PAIRS.json",6302,"d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"),
    ("worker_inputs",V16_SOURCE+"/worker_inputs.py",74347,"f09b86c5bb9860e64a0da44023495d819b3b772957c2d1dedaefd8d5e9e62b61"),
    ("byte_inputs",V16_SOURCE+"/byte_inputs.py",9535,"f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
]
START=time.monotonic()
CAP=dict(opens=65536,closes=65536,stats=65536,read_calls=16384,
    read_requested=512*1024*1024,cache_names=2278,final_stats=2278,
    input_bytes=8*1024*1024)
C={k:0 for k in CAP}; C.update(read_returned=0,cache_bytes_hashed=0)
R=dict(schema="hepta.native35.cache2268.inventory.v1",inventory_complete=False,
    cache_original_gate_passes_now=None,fixed_pair_integrity_now=None,
    first_error=None,errors=[],inputs_before=[],inputs_after=[],files=[],
    pairs=[],inode_groups=[],repair_candidates=[],config_observations=[],
    root_before=None,root_after=None,metadata_order=
    ["dev","ino","mode","uid","gid","nlink","size","mtime_ns","ctime_ns"],
    counters=C,limits=CAP,cache_writes=0,other_file_writes=0,
    Cargo_calls=0,Owner_calls=0,test_calls=0,automatic_retry=False,
    failed_cli_reclassified=False,actual_repair=None)
FDS={}; ROOT=None; MANIFEST=None; PAIRS=None; BEFORE={}
def need(ok,reason):
    if not ok:
        raise ValueError(reason)
def tick():
    need(time.monotonic()-START<=100,"work_deadline")
def reserve(k,n=1):
    need(type(n) is int and 0<=n<=CAP[k]-C[k],"budget:"+k); C[k]+=n
def fail(stage,error):
    row={"stage":stage,"type":type(error).__name__,"message":str(error)[:320]}
    R["errors"].append(row)
    if R["first_error"] is None:
        R["first_error"]=row
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
        s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def stfd(fd):
    tick(); reserve("stats"); return os.fstat(fd)
def stname(parent,name):
    tick(); reserve("stats"); return os.stat(name,dir_fd=parent,follow_symlinks=False)
def op(name,flags,parent=None):
    tick(); reserve("opens")
    fd=os.open(name,flags|os.O_CLOEXEC,dir_fd=parent); FDS[fd]=name
    return fd
def cl(fd):
    if fd in FDS:
        FDS.pop(fd); reserve("closes")
        try:
            os.close(fd)
        except BaseException as error:
            fail("close",error); raise
def directory(path):
    parts=path.split("/")
    need(parts[0]=="" and all(x not in ("",".","..") for x in parts[1:]),
        "absolute_directory")
    fd=op("/",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in parts[1:]:
            nxt=op(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,fd)
            cl(fd); fd=nxt
        return fd
    except BaseException as error:
        fail("directory:"+path,error); cl(fd); raise
def relative_parts(rel,alias=False):
    need(type(rel) is str and 0<len(rel)<=4096 and "\x00" not in rel,"relative")
    parts=rel.split("/")
    need(len(parts)<=32 and all(p not in ("",".","..") for p in parts),"components")
    need(alias or ".git" not in parts,"manifest_excludes_checkout_dotgit")
    return parts
def parent_for(rel,alias=False):
    parts=relative_parts(rel,alias); parent=ROOT
    try:
        for part in parts[:-1]:
            nxt=op(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,parent)
            if parent!=ROOT:
                cl(parent)
            parent=nxt
        return parent,parts[-1]
    except BaseException as error:
        fail("parent:"+rel,error)
        if parent!=ROOT:
            cl(parent)
        raise
def hash_file(parent,name,size,row,keep=False,expected_stamp=None):
    row["before"]=before=stamp(stname(parent,name))
    need(stat.S_ISREG(before[2]),"regular_file")
    need(before[6]==size,"expected_size")
    if expected_stamp is not None:
        need(before==expected_stamp,"same_input_epoch")
    fd=op(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,parent)
    try:
        row["opened"]=stamp(stfd(fd)); need(row["opened"]==before,"name_open_identity")
        h=hashlib.sha256(); chunks=[]; total=0
        while total<size:
            tick(); n=min(1048576,size-total)
            reserve("read_calls"); reserve("read_requested",n)
            block=os.pread(fd,n,total); C["read_returned"]+=len(block)
            need(0<len(block)<=n,"premature_eof")
            h.update(block); total+=len(block); row["bytes_hashed"]=total
            if keep:
                chunks.append(block)
        tick(); reserve("read_calls"); reserve("read_requested",1)
        tail=os.pread(fd,1,size); C["read_returned"]+=len(tail)
        row["actual_pin"]={"bytes":total,"sha256":h.hexdigest()}; row["eof"]=tail==b""
        row["fd_after"]=stamp(stfd(fd)); row["after"]=stamp(stname(parent,name))
        need(row["eof"] and row["fd_after"]==row["after"]==before,"stable_full_read")
        row["stable"]=True
        return b"".join(chunks) if keep else None
    except BaseException as error:
        row["error"]={"type":type(error).__name__,"message":str(error)[:320]}
        fail("read:"+row.get("relative",name),error); raise
    finally:
        cl(fd)
def input_read(spec,rows,expected=None,keep=True):
    role,path,size,digest=spec
    row={"role":role,"path":path,"expected":{"bytes":size,"sha256":digest},"stable":False}
    rows.append(row); parent,name=path.rsplit("/",1); fd=directory(parent)
    try:
        raw=hash_file(fd,name,size,row,keep,expected)
        need(row["actual_pin"]==row["expected"],"input_full_pin:"+role)
        row["pin_matches"]=True
        return raw,row["before"]
    except BaseException as error:
        fail("input:"+role,error); raise
    finally:
        cl(fd)
def unique_object(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"duplicate_json_key"); out[k]=v
    return out
def check_pin(pin):
    need(type(pin) is dict and set(pin)=={"bytes","sha256"} and
        type(pin["bytes"]) is int and 0<=pin["bytes"]<=384*1024*1024 and
        type(pin["sha256"]) is str and len(pin["sha256"])==64 and
        set(pin["sha256"])<=set("0123456789abcdef"),"pin_shape")
def admit(raw):
    parent=json.loads(raw["v16_result"],object_pairs_hook=unique_object)
    failed=json.loads(raw["cli6_v6_failure"],object_pairs_hook=unique_object)
    pairs=json.loads(raw["pairs"],object_pairs_hook=unique_object)
    need(parent["schema"]=="ndu.worker.joint-original17-audio23.root-joined-epoch.v16" and
        parent["passed"] is False and parent["passed_cases"]==6 and
        parent["source_freeze_sha256"]=="05cf7d6e04b14f260f218ac55e836541e074cfa67e3c1837d923dbe433c2016e",
        "original_v16_failure_preserved")
    snap=parent["new_cache_checks"]
    need(type(snap) is list and len(snap)==2 and all(s["complete"] is True and
        s["bytes"]==343508292 and len(s["files"])==2268 for s in snap),"closed_v16_cache")
    old={k:v["pin"] for k,v in snap[0]["files"].items()}
    new={k:v["pin"] for k,v in snap[-1]["files"].items()}
    need(old==new and sum(p["bytes"] for p in new.values())==343508292,"original_2268_pins")
    for rel,pin in new.items():
        relative_parts(rel); check_pin(pin)
        meta=snap[-1]["files"][rel]["metadata"]
        need(type(meta) is list and len(meta)==9 and all(type(x) is int for x in meta),
            "original_metadata")
    need(failed["schema"]=="hepta.native35.stage.v1" and failed["stage"]=="cli6" and
        failed["passed"] is False and failed["passed_cases"]==0 and
        failed["Cargo_calls"]==failed["actual_owner_attempts"]==0 and
        failed["commands"]==[] and failed["first_error"]==
        {"message":"single_new_cache_file","type":"RuntimeError"},"exact_cli6_failure")
    need(failed["short_tmp"]["created"] is True and failed["short_tmp"]["path"]==
        "/home/qian-qi/.cache/n35c6-282018167c22-v1" and
        failed["short_tmp"]["observations"][-1]["remaining_entries"]==[],
        "retained_created_empty_short_root")
    need(pairs["schema"]=="ndu.owner.fixed-cargo-pack-pairs.v1" and
        len(pairs["pairs"])==10,"fixed_ten_pairs")
    seen=set()
    for pair in pairs["pairs"]:
        p,a=pair["primary"],pair["alias"]
        relative_parts(p); relative_parts(a,True); check_pin(pair["pin"])
        need(p in new and a not in new and p not in seen and a not in seen and
            new[p]==pair["pin"],"ten_disjoint_fixed_aliases")
        seen.update((p,a))
    need(sum(p["pin"]["bytes"] for p in pairs["pairs"])==77310790,"ten_alias_bytes")
    allpins=dict(new); allpins.update((p["alias"],p["pin"]) for p in pairs["pairs"])
    need(len(allpins)==2278,"exact_2278_distinct_names")
    cache_open_calls=sum(2*len(r.split("/"))-1 for r in allpins)
    input_open_calls=2*sum(len(path.rsplit("/",1)[0].split("/"))+1 for _,path,_,_ in FIXED)
    root_open_calls=2*len(CACHE.split("/"))
    read_calls=sum((p["bytes"]+1048575)//1048576+1 for p in allpins.values())
    read_calls+=2*sum((n+1048575)//1048576+1 for _,_,n,_ in FIXED)
    predicted={"opens":cache_open_calls+input_open_calls+root_open_calls,
        "closes":cache_open_calls+input_open_calls+root_open_calls,
        "stats":2278*5+3+5*2*4+4,"read_calls":read_calls,
        "read_requested":420819082+2*4880348+2278+10}
    need(all(predicted[k]<=CAP[k] for k in predicted),"projected_fixed_complete_budget")
    R["normal_nonshort_projection"]=predicted
    R["retained_failure"]={"path":FAILURE,
        "pin":{"bytes":49350,"sha256":FIXED[1][3]},
        "first_error":failed["first_error"],"commands":0,"Cargo_calls":0,"passed_cases":0,
        "cache_prefix_paths":list(failed["cache_snapshots"][0]["files"]),
        "cache_prefix_bytes":failed["cache_snapshots"][0]["bytes"],
        "after_error":failed["cleanup_errors"],"short_tmp_preserved":failed["short_tmp"]["path"]}
    R["manifest_projection"]={"source":V16_RESULT,"field":"new_cache_checks[-1].files",
        "manifest_files":2268,"manifest_bytes":343508292,"extra_fixed_aliases":10,
        "alias_bytes":77310790,"all_distinct_names":2278,"all_payload_bytes":420819082}
    return snap[-1]["files"],pairs["pairs"]
def observe(rel,pin,kind,historical=None):
    reserve("cache_names")
    row={"relative":rel,"kind":kind,"expected_pin":pin,"historical_metadata":historical,
        "stable":False,"pin_matches":False,"final_metadata_equal":False}
    R["files"].append(row); parent=None
    try:
        parent,name=parent_for(rel,kind=="fixed_alias")
        hash_file(parent,name,pin["bytes"],row)
        row["pin_matches"]=row["actual_pin"]==pin
        row["historical_metadata_equal"]=None if historical is None else row["before"]==historical
        C["cache_bytes_hashed"]+=row["actual_pin"]["bytes"]
        need(row["pin_matches"],"original_content_pin_mismatch")
    except BaseException as error:
        row["error"]={"type":type(error).__name__,"message":str(error)[:320]}
        fail("cache:"+rel,error)
    finally:
        if parent is not None and parent!=ROOT:
            cl(parent)
def final_metadata(row):
    reserve("final_stats"); parent=None
    try:
        parent,name=parent_for(row["relative"],row["kind"]=="fixed_alias")
        row["final"]=stamp(stname(parent,name))
        row["final_metadata_equal"]=row.get("stable",False) and row["final"]==row.get("before")
        if row.get("stable",False):
            need(row["final_metadata_equal"],"same_run_metadata_changed")
    except BaseException as error:
        row["final_error"]={"type":type(error).__name__,"message":str(error)[:320]}
        fail("final_metadata:"+row["relative"],error)
    finally:
        if parent is not None and parent!=ROOT:
            cl(parent)
def evaluate():
    rows={r["relative"]:r for r in R["files"]}
    primary={p["primary"]:p for p in PAIRS}
    for p in PAIRS:
        left,right=rows[p["primary"]],rows[p["alias"]]
        lm,rm=left.get("final"),right.get("final")
        pair_ok=bool(lm and rm and lm==rm and lm[5]==2 and
            all(r["stable"] and r["pin_matches"] and r["final_metadata_equal"] for r in (left,right)))
        record={"primary":p["primary"],"alias":p["alias"],"pin":p["pin"],
            "same_final_stamp":bool(lm and rm and lm==rm),"exact_pair_nlink2":pair_ok}
        R["pairs"].append(record)
        if not pair_ok:
            R["repair_candidates"].append({"kind":"fixed_pair","primary":p["primary"],
                "alias":p["alias"],"reason":"fixed_two-name_pair_not_currently_closed",
                "content_ready":bool(left["pin_matches"] and right["pin_matches"]),
                "no_repair_authorized":True})
    pair_lookup={r["primary"]:r for r in R["pairs"]}
    group={}
    for rel,row in rows.items():
        meta=row.get("final")
        if meta is not None and stat.S_ISREG(meta[2]):
            group.setdefault((meta[0],meta[1]),[]).append(rel)
        if row["kind"]=="manifest":
            valid=bool(row["stable"] and row["pin_matches"] and row["final_metadata_equal"] and meta)
            if valid and rel in primary and meta[5]==2:
                valid=pair_lookup[rel]["exact_pair_nlink2"]
            elif valid:
                valid=meta[5]==1
            row["original_gate_pass"]=bool(valid)
            if not valid and rel not in primary:
                R["repair_candidates"].append({"kind":"single_manifest_name",
                    "relative":rel,"reason":"original_single_file_gate_not_closed",
                    "content_ready":row["pin_matches"],"no_repair_authorized":True})
    for key,names in sorted(group.items()):
        links=sorted({rows[n]["final"][5] for n in names})
        if len(names)>1 or links!=[1]:
            R["inode_groups"].append({"dev":key[0],"ino":key[1],"known_names":sorted(names),
                "observed_nlinks":links,"unobserved_name_count_if_same_snapshot":
                links[0]-len(names) if len(links)==1 and links[0]>=len(names) else None})
    R["cache_original_gate_passes_now"]=all(rows[n]["original_gate_pass"] for n in MANIFEST)
    R["fixed_pair_integrity_now"]=all(p["exact_pair_nlink2"] for p in R["pairs"])
    R["inventory_complete"]=len(rows)==2278 and all(
        r["stable"] and r["pin_matches"] and r["final_metadata_equal"] for r in rows.values())
try:
    need(len(sys.argv)==1 and sys.executable=="/usr/bin/python3.14" and
        sys.version_info[:2]==(3,14) and sys.flags.isolated and
        sys.flags.no_site and sys.dont_write_bytecode,"fixed_interpreter_flags")
    raw={}
    for spec in FIXED:
        reserve("input_bytes",spec[2])
        raw[spec[0]],BEFORE[spec[0]]=input_read(spec,R["inputs_before"])
    MANIFEST,PAIRS=admit(raw); del raw
    ROOT=directory(CACHE); R["root_before"]=stamp(stfd(ROOT))
    for rel,saved in MANIFEST.items():
        observe(rel,saved["pin"],"manifest",saved["metadata"])
    for pair in PAIRS:
        observe(pair["alias"],pair["pin"],"fixed_alias")
    for row in R["files"]:
        final_metadata(row)
    for name in ("config","config.toml","credentials","credentials.toml"):
        tick(); row={"name":name,"absent":None}; R["config_observations"].append(row)
        try:
            row["metadata"]=stamp(stname(ROOT,name)); row["absent"]=False
        except FileNotFoundError:
            row["absent"]=True
    evaluate()
    if not all(row["absent"] is True for row in R["config_observations"]):
        R["cache_original_gate_passes_now"]=False
    again=directory(CACHE)
    try:
        R["root_after"]=stamp(stfd(again))
        need(R["root_after"]==R["root_before"]==stamp(stfd(ROOT)),"stable_cache_root")
    finally:
        cl(again)
except BaseException as error:
    fail("inventory",error)
finally:
    # Original inputs are read again; the cache payload is not rehashed a second time.
    for spec in FIXED:
        if spec[0] not in BEFORE:
            continue
        try:
            input_read(spec,R["inputs_after"],BEFORE[spec[0]],keep=False)
        except BaseException as error:
            fail("input_after:"+spec[0],error)
    for fd in list(FDS):
        try:
            cl(fd)
        except BaseException as error:
            fail("cleanup",error)
    if R["errors"] or len(R["inputs_after"])!=5:
        R["inventory_complete"]=False
R["wall_before_stdout_seconds"]=time.monotonic()-START
R["scope"]={"all_fixed_names_attempted":C["cache_names"]==2278,
    "extra_unknown_names_opened":False,"new_config_contents_opened":False,
    "namespace_snapshot_atomic":False,"sampled_metadata_observation_only":True,
    "cross_run_metadata_is_diagnostic":True,"atime_excluded_from_stamp":True,
    "runtime_library_full_identity_not_claimed":True,
    "exit0_means_inventory_complete_not_cache_qualification":True}
R["stdout_contract"]={"bytes_cap":8*1024*1024,"write_calls_cap":2048,
    "counters_snapshot":"before_stdout; emission independently bounded"}
out=(json.dumps(R,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
if len(out)>8*1024*1024:
    R["inventory_complete"]=False
    fail("report",ValueError("full_report_exceeds_stdout_cap"))
    compact={k:R[k] for k in ("schema","inventory_complete","first_error","counters",
        "limits","scope","manifest_projection","retained_failure") if k in R}
    compact["report_compacted"]=True
    compact["original_gate_complete_evidence"]=False
    compact["errors"]=[{"stage":e["stage"],"type":e["type"]} for e in R["errors"]]
    compact["files"]=[{k:r[k] for k in ("relative","kind","stable","pin_matches",
        "final_metadata_equal","original_gate_pass") if k in r} for r in R["files"]]
    out=(json.dumps(compact,sort_keys=True,separators=(",",":"))+"\n").encode()
try:
    need(len(out)<=8*1024*1024,"stdout_cap")
    offset=0; stdout_calls=0
    while offset<len(out):
        need(stdout_calls<2048,"stdout_calls"); stdout_calls+=1
        n=os.write(1,out[offset:]); need(n>0,"stdout_nonzero_write"); offset+=n
except BaseException:
    os._exit(1)
raise SystemExit(0 if R["inventory_complete"] else 1)
