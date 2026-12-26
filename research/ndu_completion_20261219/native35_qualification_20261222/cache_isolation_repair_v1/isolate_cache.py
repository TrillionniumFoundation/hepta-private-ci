"""Fixed four-pair repair; source-only delivery. Root alone authorizes execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cache_isolation_repair_v1")
SOURCE, OUTPUT, STAGE = ROOT / "source_v1", ROOT / "run_v1", ROOT / "temp_v1"
AUTH = ROOT / "AUTH.json"
CACHE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home")
PLAN_PIN = {"bytes":9681,"sha256":"048cd46c59e66f11178a559b7bbff6ee4d39bd3ea30ecfc18ed59ec67e57df91"}
CAPS = {"h_seconds":120,"work_seconds":90,"final_seconds":110,"rss_bytes":268435456,"cpu_percent":100,"chunk_bytes":1048576,"read_bytes":671088640,"write_requested_bytes":134217728,"read_calls":1024,"write_calls":512,"opens":1024,"closes":1024,"metadata_calls":4096,"namespace_mutations":64,"metadata_mutations":8,"fsync_calls":256,"journal_bytes":2097152,"result_bytes":2097152,"manifest_bytes":65536,"trace_bytes":262144,"trace_rows":2048,"terminal_bytes":524288,"terminal_write_calls":1024,"terminal_requested_bytes":4194304,"new_payload_bytes":76248916,"peak_extra_payload_bytes_by_name":194244048,"free_before_bytes":93026132,"work_read_bytes":469762048,"work_write_requested_bytes":100663296,"work_read_calls":768,"work_write_calls":448,"work_opens":896,"work_metadata_calls":3584,"work_namespace_mutations":60,"work_metadata_mutations":8,"work_fsync_calls":224}
START, CLOSING = time.monotonic(), False
FDS, WRITABLE, ERRORS, INPUTS, TRACE = {}, set(), [], {}, []
TRACE_RESERVED = 0
WORK = dict(read_requested=0,read_returned=0,write_requested=0,write_returned=0,
    read_calls=0,write_calls=0,opens=0,closes=0,metadata_calls=0,
    namespace_mutations=0,metadata_mutations=0,fsync_calls=0)
STATE = dict(phase="admission",first_error=None,steps=[],groups=[],copies=0,
    installed_pairs=0,already_valid_pairs=0,before=[],after=[],source_after={},
    source_after_complete=False,stage_created=False,stage_removed=False)
WORK_CAP = dict(read_requested="work_read_bytes",write_requested="work_write_requested_bytes",
    read_calls="work_read_calls",write_calls="work_write_calls",opens="work_opens",
    metadata_calls="work_metadata_calls",namespace_mutations="work_namespace_mutations",
    metadata_mutations="work_metadata_mutations",fsync_calls="work_fsync_calls")
TOTAL_CAP = dict(read_requested="read_bytes",write_requested="write_requested_bytes")
def need(ok,message):
    if not ok:
        raise RuntimeError(message)
def fail(phase,exc):
    row={"phase":phase,"type":type(exc).__name__,"message":str(exc)[:320]}
    ERRORS.append(row)
    if STATE["first_error"] is None:
        STATE["first_error"]=row
def clock():
    need(time.monotonic()-START < CAPS["final_seconds" if CLOSING else "work_seconds"],
         "repair_deadline")
def charge(key,n=1):
    clock()
    cap=CAPS[TOTAL_CAP.get(key,key)]
    if not CLOSING and key in WORK_CAP:
        cap=min(cap,CAPS[WORK_CAP[key]])
    need(type(n) is int and 0<=n<=cap-WORK[key],"budget:"+key)
    WORK[key]+=n
def encode(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=True,allow_nan=False,
                       separators=(",",":"))+"\n").encode()
def parse(raw):
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,"duplicate_json_key")
            result[k]=v
        return result
    def invalid(value):
        raise RuntimeError("nonfinite_json:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
def traced(kind,label,call,requested=None):
    global TRACE_RESERVED
    row=dict(sequence=len(TRACE),kind=kind,label=str(label)[:192],
             requested=requested,returned=None,error=None)
    reserve=len(encode(dict(row,error={"type":"X"*96,"message":"X"*320},returned=999999999)))
    need(len(TRACE)<CAPS["trace_rows"] and TRACE_RESERVED+reserve<=CAPS["trace_bytes"],
         "bounded_syscall_trace")
    TRACE_RESERVED+=reserve; TRACE.append(row)
    try:
        result=call()
        row["returned"]=result if type(result) is int else True
        return result
    except BaseException as exc:
        row["error"]={"type":type(exc).__name__[:96],"message":str(exc)[:320]}
        raise
def meta(call):
    charge("metadata_calls"); return call()
def fst(fd):
    return meta(lambda:os.fstat(fd))
def lst(parent,name):
    return meta(lambda:os.stat(name,dir_fd=parent,follow_symlinks=False))
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def shown(s):
    return [str(n) for n in stamp(s)]
def opened(path,flags,mode=0o600,parent=None):
    charge("opens")
    fd=os.open(path,flags|os.O_CLOEXEC|os.O_NOFOLLOW,mode,dir_fd=parent)
    FDS[fd]=str(path)
    if flags & (os.O_WRONLY|os.O_RDWR):
        WRITABLE.add(fd)
    return fd
def closed(fd):
    if fd in FDS:
        FDS.pop(fd); WRITABLE.discard(fd)
        # Every successful open has at most one close attempt, including timeout cleanup.
        WORK["closes"]+=1
        try:
            need(WORK["closes"]<=CAPS["closes"],"close_cap")
            os.close(fd)
        except BaseException as exc:
            fail("close",exc)
def directory(path):
    path=Path(path)
    need(path.is_absolute() and ".." not in path.parts,"fixed_absolute_path")
    fd=opened("/",os.O_RDONLY|os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            nxt=opened(part,os.O_RDONLY|os.O_DIRECTORY,parent=fd)
            closed(fd); fd=nxt
        return fd
    except BaseException as exc:
        fail("directory:"+str(path),exc)
        closed(fd); raise
def relparent(root,relative):
    parts=relative.split("/")
    need(2<=len(parts)<=16 and all(x not in ("",".","..") for x in parts),
         "fixed_relative_name")
    parent=root
    try:
        for part in parts[:-1]:
            nxt=opened(part,os.O_RDONLY|os.O_DIRECTORY,parent=parent)
            if parent!=root:
                closed(parent)
            parent=nxt
        return parent,parts[-1]
    except BaseException as exc:
        fail("relative_parent:"+relative,exc)
        if parent!=root:
            closed(parent)
        raise
def read_at(fd,offset,count):
    charge("read_calls"); charge("read_requested",count)
    data=os.pread(fd,count,offset); WORK["read_returned"]+=len(data)
    need(len(data)<=count,"read_return_bound"); return data
def write_all(fd,data):
    need(fd in WRITABLE,"write_only_new_or_owned_output_fd")
    offset=0
    while offset<len(data):
        block=data[offset:]; charge("write_calls"); charge("write_requested",len(block))
        n=traced("write",FDS[fd],lambda:os.write(fd,block),len(block))
        need(0<n<=len(block),"positive_bounded_write")
        WORK["write_returned"]+=n; offset+=n
def sync(fd):
    charge("fsync_calls")
    traced("fsync",FDS[fd],lambda:os.fsync(fd))
def hash_fd(fd,limit,keep=False):
    before=fst(fd)
    need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=limit,"regular_bounded_file")
    h,chunks,offset=hashlib.sha256(),[],0
    while offset<before.st_size:
        data=read_at(fd,offset,min(CAPS["chunk_bytes"],before.st_size-offset))
        need(data,"short_payload"); h.update(data); offset+=len(data)
        if keep:
            chunks.append(data)
    need(read_at(fd,offset,1)==b"","exact_eof")
    need(stamp(before)==stamp(fst(fd)),"metadata_changed_during_full_read")
    return {"bytes":offset,"sha256":h.hexdigest()},b"".join(chunks),shown(before)
def file_read(path,limit,expected=None,keep=False):
    parent=directory(Path(path).parent); fd=None
    try:
        before=lst(parent,Path(path).name)
        need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=limit,"input_regular_bound")
        # Interpreter and ordinary source may be owned by root: no O_NOATIME here.
        fd=opened(Path(path).name,os.O_RDONLY|os.O_NONBLOCK,parent=parent)
        found,raw,identity=hash_fd(fd,limit,keep)
        need(identity==shown(before)==shown(lst(parent,Path(path).name)),"input_name_fd_stable")
        need(expected is None or found==expected,"fixed_input_pin:"+str(path))
        return found,raw,identity
    except BaseException as exc:
        fail("input_read:"+str(path),exc)
        raise
    finally:
        if fd is not None:
            closed(fd)
        closed(parent)
def fixed_input(path,limit,expected=None,keep=False):
    found,raw,identity=file_read(path,limit,expected,keep)
    INPUTS[str(path)]={"pin":found,"metadata":identity,"limit":limit}
    return raw
def absent(parent,name):
    try:
        lst(parent,name)
    except FileNotFoundError:
        return
    raise RuntimeError("create_only_name_exists:"+name)
def private(fd):
    s=fst(fd)
    need(stat.S_ISDIR(s.st_mode) and stat.S_IMODE(s.st_mode)==0o700 and
         s.st_uid==s.st_gid==1000,"private_owned_directory")
    return s
def regular(s,g,links):
    need(stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode)==0o600 and
         s.st_uid==s.st_gid==1000 and s.st_size==g["pin"]["bytes"] and
         s.st_nlink==links,"fixed_regular_payload_metadata")
def old_check(g):
    s=fst(g["old_fd"])
    need(shown(s)==g["old_current"],"old_fd_changed_since_last_observation")
    need(meta(lambda:os.listxattr(g["old_fd"]))==[],"old_xattrs_empty")
    return s
def same_name(parent,name,fd,g,links):
    a,b=lst(parent,name),fst(fd); regular(a,g,links)
    need(stamp(a)==stamp(b),"name_fd_exact_metadata")
    return a
class Journal:
    def __init__(self,out):
        self.out,self.bytes,self.written,self.durable=out,0,0,0
        charge("namespace_mutations")
        self.fd=traced("create","JOURNAL.jsonl",lambda:opened(
            "JOURNAL.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,parent=out))
        sync(out)
    def emit(self,event,detail):
        raw=encode({"sequence":self.written,"event":event,"detail":detail})
        need(self.bytes+len(raw)<=CAPS["journal_bytes"],"journal_cap")
        self.bytes+=len(raw); write_all(self.fd,raw); self.written+=1
        sync(self.fd); self.durable+=1
def mutate(journal,label,paths,operation,dirs,g=None,removed=0,touch_old=False,kind="namespace"):
    need(STATE["first_error"] is None and not ERRORS,"no_prior_error_before_mutation")
    before=shown(old_check(g)) if g is not None else None
    step={"index":len(STATE["steps"]),"action":label,"paths":paths,"kind":kind,
          "syscall_returned":False,"directory_sync_complete":False,
          "old_before":before,"old_after":None}
    STATE["steps"].append(step); journal.emit("intent",step)
    charge("namespace_mutations" if kind=="namespace" else "metadata_mutations")
    value=traced(kind,label,operation); step["syscall_returned"]=True
    if g is not None:
        g["old_removed"]+=removed
        after=shown(fst(g["old_fd"])); step["old_after"]=after
        a,b=[int(x) for x in after],[int(x) for x in before]
        need(a[:5]==b[:5] and a[6:8]==b[6:8] and a[5]==b[5]-removed,
             "old_fields_or_expected_link_delta")
        need(touch_old or after==before,"unrelated_old_inode_changed")
        need(meta(lambda:os.listxattr(g["old_fd"]))==[],"old_xattrs_after")
        g["old_current"]=after; step["old_after"]=after
    for fd in dirs:
        sync(fd)
    step["directory_sync_complete"]=True; journal.emit("done",step)
    return value
def admissible_pin(p,cap):
    need(type(p) is dict and set(p)=={"bytes","sha256"} and type(p["bytes"]) is int and
         0<p["bytes"]<=cap and type(p["sha256"]) is str and
         re.fullmatch("[0-9a-f]{64}",p["sha256"]),"pin_shape")
def inventory_admission(plan,raw):
    inv=parse(raw["inventory"]); parent=parse(raw["v16_result"])
    previous=parse(raw["cli6_v6_failure"]); pairs=parse(raw["pairs"])
    scope=parse(raw["scope"]); review=parse(raw["root_review"])
    need(parent["schema"]=="ndu.worker.joint-original17-audio23.root-joined-epoch.v16" and
         parent["passed"] is False and parent["passed_cases"]==6 and
         parent["source_freeze_sha256"]=="05cf7d6e04b14f260f218ac55e836541e074cfa67e3c1837d923dbe433c2016e",
         "v16_failure_preserved")
    snaps=parent["new_cache_checks"]
    need(len(snaps)==2 and all(s["complete"] is True and s["bytes"]==343508292 and
         len(s["files"])==2268 for s in snaps),"original_2268_complete")
    pins={k:v["pin"] for k,v in snaps[-1]["files"].items()}
    need(pins=={k:v["pin"] for k,v in snaps[0]["files"].items()} and
         sum(p["bytes"] for p in pins.values())==343508292,"original_manifest_pins")
    need(previous["schema"]=="hepta.native35.stage.v1" and previous["stage"]=="cli6" and
         previous["passed"] is False and previous["passed_cases"]==0 and
         previous["Cargo_calls"]==previous["actual_owner_attempts"]==0 and
         previous["commands"]==[] and previous["first_error"]==
         {"message":"single_new_cache_file","type":"RuntimeError"},"cli6_zero_command_failure")
    need(previous["short_tmp"]["created"] is True and previous["short_tmp"]["path"]==
         "/home/qian-qi/.cache/n35c6-282018167c22-v1" and
         previous["short_tmp"]["observations"][-1]["remaining_entries"]==[],"old_short_root_retained")
    need(pairs["schema"]=="ndu.owner.fixed-cargo-pack-pairs.v1" and
         len(pairs["pairs"])==10,"fixed_ten_pairs")
    allpins=dict(pins); pairmap={}
    for row in pairs["pairs"]:
        a,b=row["primary"],row["alias"]
        need(a in pins and b not in allpins and a not in pairmap and
             pins[a]==row["pin"],"original_pair_join")
        allpins[b]=row["pin"]; pairmap[a]=row
    need(len(allpins)==2278 and sum(p["bytes"] for p in allpins.values())==420819082,
         "all_original_names_and_bytes")
    need(inv["schema"]=="hepta.native35.cache2268.inventory.v1" and
         inv["inventory_complete"] is True and inv["first_error"] is None and
         inv["errors"]==[] and len(inv["files"])==2278 and len(inv["pairs"])==10 and
         len(inv["repair_candidates"])==4,"complete_original_inventory")
    seen={}; nmeta=0
    for row in inv["files"]:
        name=row["relative"]
        need(name in allpins and name not in seen and row["expected_pin"]==
             row["actual_pin"]==allpins[name],"inventory_original_pin_join")
        need(all(row[k] is True for k in ("stable","pin_matches","final_metadata_equal","eof")),
             "inventory_full_read_and_final")
        before=row["before"]
        need(type(before) is list and len(before)==9 and all(type(n) is int for n in before) and
             before==row["opened"]==row["fd_after"]==row["after"]==row["final"],
             "inventory_same_epoch_metadata")
        seen[name]=row; nmeta+=1
    need(len(inv["inputs_before"])==len(inv["inputs_after"])==5,"inventory_five_inputs")
    for spec,a,b in zip(plan["fixed_original_inputs"],inv["inputs_before"],inv["inputs_after"]):
        expected={k:spec[k] for k in ("bytes","sha256")}
        need(a["role"]==b["role"]==spec["role"] and a["path"]==b["path"]==spec["path"] and
             a["actual_pin"]==b["actual_pin"]==expected and
             a["stable"] is True and b["stable"] is True and
             a["pin_matches"] is True and b["pin_matches"] is True and
             a["before"]==b["before"],"inventory_original_inputs_closed")
    need(inv["cache_original_gate_passes_now"] is False and inv["fixed_pair_integrity_now"] is False and
         len(inv["config_observations"])==4 and all(x["absent"] is True for x in inv["config_observations"]),
         "historical_failure_is_link_scope_not_config_repair")
    selected={(g["primary"],g["alias"]) for g in plan["groups"]}
    need(selected=={(r["primary"],r["alias"]) for r in inv["repair_candidates"] if
         r["kind"]=="fixed_pair" and r["content_ready"] is True and
         r["no_repair_authorized"] is True},"exact_four_repair_candidates")
    need(scope["schema"]=="hepta.cache2268.root-reviewed-repair-scope.v1" and
         scope["repair_pair_count"]==4 and scope["ordinary_single_repairs"]==0 and
         scope["unchanged_good_pairs"]==6 and scope["copy_payload_bytes"]==76248916 and
         scope["all_rows_fully_verified"] is True and scope["cache_writes_authorized_here"] is False,
         "root_scope_identity")
    need(review["schema"]=="hepta.cache2268.inventory.root-actual-review.v1" and
         review["inventory_complete"] is True and review["all_descriptors_closed"] is True and
         review["every_file_full_pin_and_same_epoch_metadata_verified"] is True and
         review["five_fixed_inputs_first_last_equal"] is True and
         review["result"]=={k:plan["inventory"][k] for k in ("bytes","sha256")} and
         review["job"]["id"]==plan["inventory"]["job_id"] and
         review["job"]["request_digest"]==plan["inventory"]["request_digest"] and
         review["job"]["exit_code"]==0 and all(review["job"][k] is True for k in
         ("complete","durable","terminal_confirmed","whole_stdout_file_collected")),"root_review_pin_semantics")
    for g,r in zip(plan["groups"],scope["repair_rows"]):
        need(g["primary"]==r["primary"] and g["alias"]==r["alias"] and g["pin"]==r["pin"] and
             pairmap[g["primary"]]["alias"]==g["alias"] and
             pairmap[g["primary"]]["pin"]==g["pin"],"fixed_pair_original_bytes")
        for role in ("primary","alias"):
            old=seen[g[role]]["final"]
            need(old==[int(x) for x in r[role+"_final"]]==
                 [int(x) for x in g["historical_"+role]],"historical_scope_exact")
    STATE["inventory"]={"pin":INPUTS[plan["inventory"]["path"]]["pin"],
        "rows_verified":nmeta,"original_manifest_files":2268,"fixed_pairs":10,
        "selected_pairs":4,"ordinary_single_repairs":0,"historical_gate_pass":False,
        "historical_version_not_current_epoch":True}
    STATE["historical_failure"]={"pin":INPUTS[plan["fixed_original_inputs"][1]["path"]]["pin"],
        "first_error":previous["first_error"],"Owner":0,"Cargo":0,"tests":0,
        "short_root_preserved":previous["short_tmp"]["path"]}
def admission(auth_sha):
    need(sys.flags.isolated==1 and sys.flags.no_site==1 and sys.dont_write_bytecode,
         "isolated_stdlib_no_bytecode")
    need(sys.executable=="/usr/bin/python3.14" and sys.version_info[:2]==(3,14) and
         os.getuid()==os.geteuid()==os.getgid()==os.getegid()==1000,"fixed_python_owner")
    need(type(auth_sha) is str and re.fullmatch("[0-9a-f]{64}",auth_sha),"authority_sha256")
    raw=fixed_input(AUTH,16384,keep=True)
    need(hashlib.sha256(raw).hexdigest()==auth_sha,"authority_exact_bytes")
    a=parse(raw)
    fields={"schema","key","approved","source_freeze","source_publication",
            "root_only_known_dispatcher","known_H_inventory_complete","known_H_statuses",
            "shared_inode_effect_ack","observational_race_limits_ack","external_writer_exclusion"}
    need(set(a)==fields and a["schema"]=="hepta.native35.cache-isolation-repair.authority.v1" and
         a["key"]=="ndu-native35-four-pair-isolation-282018167c22-v1" and
         all(a[k] is True for k in ("approved","root_only_known_dispatcher",
         "known_H_inventory_complete","shared_inode_effect_ack","observational_race_limits_ack")) and
         a["external_writer_exclusion"] is None and
         type(a["source_publication"]) is str and re.fullmatch("[0-9a-f]{40}",a["source_publication"]),
         "root_known_scope_authority")
    jobs=a["known_H_statuses"]
    jf={"job_id","request_digest","exit_code","terminal_confirmed","complete","durable","stdout_eof","stderr_eof"}
    need(type(jobs) is list and 2<=len(jobs)<=32,"known_jobs_bound")
    for j in jobs:
        need(type(j) is dict and set(j)==jf and type(j["job_id"]) is str and
             re.fullmatch("[0-9a-z-]{1,96}",j["job_id"]) and type(j["request_digest"]) is str and
             re.fullmatch("[0-9a-f]{64}",j["request_digest"]) and type(j["exit_code"]) is int and
             all(j[k] is True for k in ("terminal_confirmed","complete","durable","stdout_eof","stderr_eof")),
             "known_job_terminal")
    need(len({j["job_id"] for j in jobs})==len(jobs),"distinct_known_jobs")
    admissible_pin(a["source_freeze"],65536)
    f=parse(fixed_input(SOURCE/"SOURCE_FREEZE.json",65536,a["source_freeze"],True))
    need(f["schema"]=="hepta.native35.cache-isolation-repair.source-freeze.v1" and
         set(f["files"])=={"isolate_cache.py","PLAN.json","REPAIR_SCOPE.json","ROOT_REVIEW.json"},
         "fixed_four_source_payloads")
    for v in f["files"].values():
        admissible_pin(v,65536)
    fixed_input(SOURCE/"isolate_cache.py",65536,f["files"]["isolate_cache.py"])
    raw=fixed_input(SOURCE/"PLAN.json",65536,f["files"]["PLAN.json"],True)
    need({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==PLAN_PIN,"frozen_plan")
    plan=parse(raw)
    need(plan["caps"]==CAPS and plan["root"]==str(ROOT) and plan["source_root"]==str(SOURCE) and
         plan["output_root"]==str(OUTPUT) and plan["stage_root"]==str(STAGE) and
         plan["authority"]==str(AUTH) and plan["cache_root"]==str(CACHE),"fixed_paths_caps")
    for spec in (plan["inventory"],plan["failure_parent"]):
        need(any(j["job_id"]==spec["job_id"] and j["request_digest"]==spec["request_digest"] and
             j["exit_code"]==spec["exit_code"] for j in jobs),"required_original_H_receipt")
    raw={}
    for name in ("scope","root_review"):
        spec=plan[name]; expected={k:spec[k] for k in ("bytes","sha256")}
        need(expected==f["files"][Path(spec["path"]).name],"source_plan_freeze_join")
        raw[name]=fixed_input(spec["path"],spec["bytes"],expected,True)
    spec=plan["python"]
    fixed_input(spec["path"],spec["bytes"],{k:spec[k] for k in ("bytes","sha256")})
    for spec in [dict(plan["inventory"],role="inventory")]+plan["fixed_original_inputs"]:
        raw[spec["role"]]=fixed_input(spec["path"],spec["bytes"],
            {k:spec[k] for k in ("bytes","sha256")},spec["role"] not in ("worker_inputs","byte_inputs"))
    inventory_admission(plan,raw)
    STATE.update(authority_pin=INPUTS[str(AUTH)]["pin"],source_publication=a["source_publication"],
        known_H_statuses=jobs,external_writer_exclusion=None)
    return plan
def canonical_parent(g,role,cache_identity):
    cache=directory(CACHE); parent=None
    try:
        need(shown(fst(cache))[:5]==cache_identity[:5],"canonical_cache_root_changed")
        parent,name=relparent(cache,g[role])
        need(name==g[role+"_name"] and shown(fst(parent))[:5]==
             shown(fst(g[role+"_parent"]))[:5],"canonical_parent_changed")
    except BaseException as exc:
        fail("canonical_parent:"+g[role],exc)
        raise
    finally:
        if parent is not None:
            closed(parent)
        closed(cache)
def prepare_groups(plan,groups,root,cache):
    cache_st=fst(cache); root_st=private(root)
    need(cache_st.st_dev==root_st.st_dev,"same_filesystem_for_backup_and_publish")
    STATE["cache_root_before"]=shown(cache_st); STATE["repair_root_before"]=shown(root_st)
    for row in plan["groups"]:
        g=dict(row,old_fd=None,new_fd=None,old_removed=0,old_current=None,
               new_current=None,record={"label":row["label"],"pin":row["pin"],
               "status":"preflight_started","historical_primary":row["historical_primary"],
               "historical_alias":row["historical_alias"],"published":[]})
        groups.append(g); STATE["groups"].append(g["record"])
        found=[]
        for role in ("primary","alias"):
            parent,name=relparent(cache,g[role])
            g[role+"_parent"],g[role+"_name"]=parent,name
            g[role+"_path"]=str(CACHE/g[role])
            s=lst(parent,name)
            need(s.st_nlink>=2,"two_names_require_two_links")
            regular(s,g,s.st_nlink); found.append(s)
            STATE["before"].append({"path":g[role+"_path"],"metadata":shown(s)})
        need(stamp(found[0])==stamp(found[1]),"fixed_pair_same_current_inode")
        g["initial"]=shown(found[0]); g["initial_atime"]=found[0].st_atime_ns
        g["repair"]=found[0].st_nlink>2
        g["old_fd"]=opened(g["primary_name"],os.O_RDONLY|os.O_NOATIME|os.O_NONBLOCK,
                           parent=g["primary_parent"])
        g["old_current"]=g["initial"]
        old_check(g)
        pin,_,_=hash_fd(g["old_fd"],g["pin"]["bytes"])
        need(pin==g["pin"],"fresh_current_original_payload")
        for role in ("primary","alias"):
            same_name(g[role+"_parent"],g[role+"_name"],g["old_fd"],g,found[0].st_nlink)
        old_check(g)
        g["record"].update(status="repair_required" if g["repair"] else "already_valid",
            current_epoch_initial=g["initial"],original_payload_pin=pin,
            historical_metadata_equal=g["initial"]==[str(n) for n in g["historical_primary"]],
            current_epoch_not_failure_time=True)
        if not g["repair"]:
            STATE["already_valid_pairs"]+=1
    identities={(int(g["initial"][0]),int(g["initial"][1])) for g in groups}
    need(len(groups)==len(identities)==4,"four_distinct_original_payload_inodes")
    for g in groups:
        old_check(g)
    space=meta(lambda:os.fstatvfs(root))
    current_required=sum(g["pin"]["bytes"] for g in groups if g["repair"])+16*1024**2
    STATE["space_before"]={"available_bytes":space.f_bavail*space.f_frsize,
        "required_bytes":current_required,"new_payload_bytes":current_required-16*1024**2,
        "external_allocations_not_excluded":True}
    need(STATE["space_before"]["available_bytes"]>=current_required,"temporary_space_reservation")
def new_guard(g,links):
    s=fst(g["new_fd"]); regular(s,g,links)
    need(shown(s)==g["new_current"],"new_inode_changed_since_last_observation")
    need(meta(lambda:os.listxattr(g["new_fd"]))==[],"new_xattrs_empty")
    return s
def new_shift(g,delta):
    after=shown(fst(g["new_fd"])); before=g["new_current"]
    STATE["steps"][-1]["new_after"]=after
    a,b=[int(x) for x in after],[int(x) for x in before]
    need(a[:5]==b[:5] and a[6:8]==b[6:8] and a[5]==b[5]+delta,
         "new_inode_expected_link_delta")
    g["new_current"]=after
def target_pair(g,fd,links):
    for role in ("primary","alias"):
        same_name(g[role+"_parent"],g[role+"_name"],fd,g,links)
def isolate(plan,groups,journal,root,cache):
    stage=None; active=[g for g in groups if g["repair"]]
    STATE["phase"]="stage_all_new_two_link_pairs"
    if active:
        mutate(journal,"mkdir_stage",[str(STAGE)],
               lambda:os.mkdir(STAGE.name,0o700,dir_fd=root),[root])
        STATE["stage_created"]=True
        stage=opened(STAGE.name,os.O_RDONLY|os.O_DIRECTORY,parent=root)
        private(stage)
        STATE["stage_fd"]=stage
    for i,g in enumerate(groups):
        if not g["repair"]:
            continue
        g["new_names"]={r:g["label"]+".new_"+r for r in ("primary","alias")}
        g["backup_names"]={r:g["label"]+".old_"+r for r in ("primary","alias")}
        for name in list(g["new_names"].values())+list(g["backup_names"].values()):
            absent(stage,name)
        newname=g["new_names"]["primary"]
        g["new_fd"]=mutate(journal,"create_copy",[str(STAGE/newname)],
            lambda:opened(newname,os.O_RDWR|os.O_CREAT|os.O_EXCL,parent=stage),[stage],g)
        start=shown(old_check(g)); offset=0; digest=hashlib.sha256()
        while offset<g["pin"]["bytes"]:
            block=read_at(g["old_fd"],offset,min(CAPS["chunk_bytes"],g["pin"]["bytes"]-offset))
            need(block,"copy_short_input"); digest.update(block); write_all(g["new_fd"],block)
            offset+=len(block)
        need(read_at(g["old_fd"],offset,1)==b"" and shown(old_check(g))==start and
             {"bytes":offset,"sha256":digest.hexdigest()}==g["pin"],"copied_exact_original")
        mutate(journal,"preserve_new_copy_times",[str(STAGE/newname)],
            lambda:os.utime(g["new_fd"],ns=(g["initial_atime"],int(g["initial"][7]))),
            [],g,kind="metadata")
        sync(g["new_fd"])
        regular(fst(g["new_fd"]),g,1)
        need(meta(lambda:os.listxattr(g["new_fd"]))==[],"copied_file_xattrs_empty")
        alias=g["new_names"]["alias"]
        mutate(journal,"stage_second_new_link",[str(STAGE/newname),str(STAGE/alias)],
            lambda:os.link(newname,alias,src_dir_fd=stage,dst_dir_fd=stage,follow_symlinks=False),
            [stage],g)
        copied,_,identity=hash_fd(g["new_fd"],g["pin"]["bytes"])
        need(copied==g["pin"],"staged_copy_full_readback")
        for name in g["new_names"].values():
            same_name(stage,name,g["new_fd"],g,2)
        g["new_current"]=identity; STATE["copies"]+=1
        g["record"].update(copy_pin=copied,staged_two_link_metadata=identity,status="staged")
        journal.emit("copy_two_links_verified",g["record"])
    old_ids={tuple(g["initial"][:2]) for g in groups}
    new_ids={tuple(g["new_current"][:2]) for g in active}
    need(len(new_ids)==len(active) and not old_ids.intersection(new_ids),"independent_new_inodes")
    STATE["phase"]="prepublish_all_original_pins"
    for g in groups:
        for role in ("primary","alias"):
            canonical_parent(g,role,STATE["cache_root_before"])
        old_check(g); target_pair(g,g["old_fd"],int(g["initial"][5]))
        before_pin,_,_=hash_fd(g["old_fd"],g["pin"]["bytes"])
        need(before_pin==g["pin"],"all_old_full_pins_before_first_publish"); old_check(g)
        if g["repair"]:
            new_guard(g,2)
            for name in g["new_names"].values():
                same_name(stage,name,g["new_fd"],g,2)
    journal.emit("all_staging_complete_before_cache_publish",{
        "pairs_to_publish":len(active),"staged_independent_inodes":len(new_ids),
        "copy_bytes":sum(g["pin"]["bytes"] for g in active)})
    STATE["phase"]="publish_only_fixed_eight_names"
    for g in active:
        for role in ("primary","alias"):
            canonical_parent(g,role,STATE["cache_root_before"])
            parent,name=g[role+"_parent"],g[role+"_name"]
            backup,newname=g["backup_names"][role],g["new_names"][role]
            old_check(g); same_name(parent,name,g["old_fd"],g,int(g["initial"][5]))
            new_guard(g,2); same_name(stage,newname,g["new_fd"],g,2); absent(stage,backup)
            mutate(journal,"retain_old_name",[g[role+"_path"],str(STAGE/backup)],
                lambda:os.rename(name,backup,src_dir_fd=parent,dst_dir_fd=stage),
                [parent,stage],g,touch_old=True)
            same_name(stage,backup,g["old_fd"],g,int(g["initial"][5]))
            absent(parent,name); new_guard(g,2)
            mutate(journal,"link_new_into_empty_target",[str(STAGE/newname),g[role+"_path"]],
                lambda:os.link(newname,name,src_dir_fd=stage,dst_dir_fd=parent,follow_symlinks=False),
                [parent],g)
            new_shift(g,1); same_name(parent,name,g["new_fd"],g,3)
            same_name(stage,newname,g["new_fd"],g,3); new_guard(g,3)
            mutate(journal,"remove_only_new_staging_link",[str(STAGE/newname)],
                lambda:os.unlink(newname,dir_fd=stage),[stage],g)
            new_shift(g,-1); same_name(parent,name,g["new_fd"],g,2); new_guard(g,2)
            g["record"]["published"].append(role)
        target_pair(g,g["new_fd"],2); STATE["installed_pairs"]+=1
        g["record"]["status"]="published_old_backups_retained"
    STATE["phase"]="all_new_payloads_verified_before_backup_removal"
    for g in active:
        new_guard(g,2); target_pair(g,g["new_fd"],2)
        pin,_,_=hash_fd(g["new_fd"],g["pin"]["bytes"])
        need(pin==g["pin"],"installed_new_full_pin_before_backup_cleanup")
    STATE["phase"]="remove_only_fixed_old_backups"
    for g in active:
        new_guard(g,2); target_pair(g,g["new_fd"],2)
        for role in ("primary","alias"):
            backup=g["backup_names"][role]
            old_check(g)
            same_name(stage,backup,g["old_fd"],g,int(g["initial"][5])-g["old_removed"])
            mutate(journal,"unlink_fixed_old_backup",[str(STAGE/backup)],
                lambda:os.unlink(backup,dir_fd=stage),[stage],g,removed=1,touch_old=True)
        g["record"]["status"]="old_backups_removed"
    if active:
        mutate(journal,"remove_empty_stage",[str(STAGE)],
               lambda:os.rmdir(STAGE.name,dir_fd=root),[root])
        STATE["stage_removed"]=True
    return stage
def final_verify(groups,root):
    STATE["phase"]="final_full_payload_and_name_checks"
    for g in groups:
        fd=g["new_fd"] if g["repair"] else g["old_fd"]
        if g["repair"]:
            new_guard(g,2)
        else:
            old_check(g)
        pin,_,_=hash_fd(fd,g["pin"]["bytes"])
        need(pin==g["pin"],"final_target_full_pin")
        for role in ("primary","alias"):
            canonical_parent(g,role,STATE["cache_root_before"])
            s=same_name(g[role+"_parent"],g[role+"_name"],fd,g,2)
            STATE["after"].append({"path":g[role+"_path"],"pin":pin,"metadata":shown(s)})
        old_check(g)
        old_pin,_,_=hash_fd(g["old_fd"],g["pin"]["bytes"])
        need(old_pin==g["pin"],"final_old_payload_unchanged")
        old=old_check(g)
        need(old.st_nlink==int(g["initial"][5])-g["old_removed"] and
             g["old_removed"]==(2 if g["repair"] else 0),"exact_owned_old_link_delta")
        g["record"].update(status="isolated" if g["repair"] else "already_valid_verified",
            target_final_metadata=shown(fst(fd)),old_final_metadata=shown(old),
            old_final_pin=old_pin,old_links_removed=g["old_removed"])
    absent(root,STAGE.name)
def source_after():
    expected=len(INPUTS)
    for path,row in list(INPUTS.items()):
        try:
            found,_,identity=file_read(path,row["limit"],row["pin"])
            STATE["source_after"][path]={"pin":found,"metadata":identity}
            need(identity==row["metadata"],"same_run_source_metadata:"+path)
        except BaseException as exc:
            fail("source_after:"+path,exc)
    STATE["source_after_complete"]=len(STATE["source_after"])==expected and all(
        STATE["source_after"].get(p)=={"pin":r["pin"],"metadata":r["metadata"]}
        for p,r in INPUTS.items())
def partial_observation(groups):
    out={"old_fds":[],"known_names":[],"temporary_names":[]}
    complete=STATE["phase"]=="complete"
    for g in groups:
        if g.get("old_fd") in FDS:
            try:
                s=shown(fst(g["old_fd"]))
                out["old_fds"].append({"label":g["label"],"metadata":s})
                if complete:
                    need(s==g["record"]["old_final_metadata"],"late_old_inode_change")
            except BaseException as exc:
                out["old_fds"].append({"label":g["label"],"error":str(exc)[:320]})
                fail("partial_old_fd",exc)
        for role in ("primary","alias"):
            if g.get(role+"_parent") not in FDS:
                continue
            row={"path":g[role+"_path"]}
            try:
                row["metadata"]=shown(lst(g[role+"_parent"],g[role+"_name"]))
                if complete:
                    need(row["metadata"]==g["record"]["target_final_metadata"],
                         "late_target_name_change")
            except BaseException as exc:
                row["error"]=type(exc).__name__+":"+str(exc)[:320]
                if complete:
                    fail("late_target_name",exc)
            out["known_names"].append(row)
        stage=STATE.get("stage_fd")
        if stage in FDS:
            for name in [g["label"]+"."+kind+"_"+role for kind in ("new","old")
                         for role in ("primary","alias")]:
                row={"path":str(STAGE/name)}
                try:
                    row["metadata"]=shown(lst(stage,name))
                    if complete:
                        raise RuntimeError("late_temporary_name_present")
                except FileNotFoundError:
                    row["absent"]=True
                except BaseException as exc:
                    row["error"]=type(exc).__name__+":"+str(exc)[:320]
                    if complete:
                        fail("late_temporary_name",exc)
                out["temporary_names"].append(row)
    return out
def output_json(out,name,value,cap):
    raw=encode(value); need(len(raw)<=cap,"output_cap:"+name)
    charge("namespace_mutations")
    fd=traced("create",name,lambda:opened(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,parent=out))
    try:
        write_all(fd,raw); sync(fd)
    except BaseException as exc:
        fail("output_write:"+name,exc)
        raise
    finally:
        closed(fd)
    sync(out)
    expected={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    found,_,_=file_read(OUTPUT/name,cap,expected)
    return found
def main():
    global CLOSING
    groups,journal,out,root,cache=[],None,None,None,None
    report_pins={}
    try:
        need(len(sys.argv)==3 and sys.argv[1]==str(AUTH),"fixed_authority_arguments")
        plan=admission(sys.argv[2]); os.umask(0o077)
        root=directory(ROOT); private(root)
        absent(root,OUTPUT.name); absent(root,STAGE.name)
        charge("namespace_mutations")
        traced("mkdir",str(OUTPUT),lambda:os.mkdir(OUTPUT.name,0o700,dir_fd=root))
        sync(root); out=opened(OUTPUT.name,os.O_RDONLY|os.O_DIRECTORY,parent=root); private(out)
        journal=Journal(out)
        journal.emit("admitted",{"key":plan["key"],"external_writer_exclusion":None,
            "known_scope_only":True,"cache_guard_not_weakened":True})
        cache=directory(CACHE)
        prepare_groups(plan,groups,root,cache)
        journal.emit("fresh_epoch_classification",{"groups":STATE["groups"],"space":STATE["space_before"]})
        isolate(plan,groups,journal,root,cache)
        CLOSING=True
        final_verify(groups,root)
    except BaseException as exc:
        CLOSING=True; fail(STATE["phase"],exc)
    CLOSING=True
    source_after()
    if STATE["first_error"] is None and not ERRORS and STATE["source_after_complete"]:
        STATE["phase"]="complete"
    STATE["partial_observation"]=partial_observation(groups)
    if journal is not None:
        try:
            if STATE["first_error"] is None and not ERRORS:
                journal.emit("verified_complete",{"copies":STATE["copies"],
                    "installed_pairs":STATE["installed_pairs"],
                    "already_valid_pairs":STATE["already_valid_pairs"],
                    "old_links_removed":[g["old_removed"] for g in groups]})
            else:
                journal.emit("first_error",{"first_error":STATE["first_error"],"phase":STATE["phase"]})
        except BaseException as exc:
            fail("final_journal",exc)
        closed(journal.fd)
    for fd in list(FDS):
        if fd!=out:
            closed(fd)
    result={"schema":"hepta.native35.cache-isolation-repair.result.v1",
        "passed":STATE["phase"]=="complete" and STATE["first_error"] is None and not ERRORS,
        "state":STATE,"source_before":INPUTS,"cleanup_errors":ERRORS,
        "work_before_outputs":dict(WORK),"syscall_trace_before_outputs":TRACE,
        "namespace_exclusion_verified_by_script":False,"unknown_names_addressed":False,
        "old_payload_write_calls":0,"old_failure_rewritten":False,
        "current_epoch_not_failure_time":True,"automatic_rollback":False,"automatic_retry":False,
        "complete_2278_live_guard":None,"CLI7_authorized":False,
        "new_retained_epoch_established_for_future_job":False}
    code=0 if result["passed"] else 1
    try:
        need(out is not None and journal is not None,"no_report_namespace_before_admission")
        jp,_,_=file_read(OUTPUT/"JOURNAL.jsonl",CAPS["journal_bytes"])
        report_pins["JOURNAL.jsonl"]=jp
        result["journal"]={"pin":jp,"complete_records_written":journal.written,
                          "complete_records_fsynced":journal.durable}
        report_pins["RESULT.json"]=output_json(out,"RESULT.json",result,CAPS["result_bytes"])
        report_pins["MANIFEST.json"]=output_json(out,"MANIFEST.json",{
            "schema":"hepta.native35.cache-isolation-repair.files.v1",
            "files":dict(report_pins)},CAPS["manifest_bytes"])
    except BaseException as exc:
        code=1; fail("final_outputs",exc)
    for fd in list(FDS):
        closed(fd)
    if ERRORS or FDS or STATE["first_error"] is not None:
        code=1
    terminal={"schema":"hepta.native35.cache-isolation-repair.terminal.v1",
        "exit_code":code,"phase":STATE["phase"],"first_error":STATE["first_error"],
        "errors":ERRORS,"state":STATE,"work_after_outputs":WORK,"syscall_trace":TRACE,
        "report_pins":report_pins,"tracked_descriptors_remaining":len(FDS),
        "complete_prefix":True,"elapsed_seconds":time.monotonic()-START,
        "stdout_emission":"independently bounded below; counters above precede stdout"}
    raw=encode(terminal)
    if len(raw)>CAPS["terminal_bytes"]:
        code=1
        raw=encode({"schema":terminal["schema"],"exit_code":1,"complete_prefix":False,
            "phase":STATE["phase"],"first_error":STATE["first_error"],"work_after_outputs":WORK,
            "report_pins":report_pins,"terminal_error":"terminal_bytes_cap"})
    calls,requested,offset=0,0,0
    try:
        need(len(raw)<=CAPS["terminal_bytes"],"bounded_terminal")
        while offset<len(raw):
            need(calls<CAPS["terminal_write_calls"] and
                 len(raw)-offset<=CAPS["terminal_requested_bytes"]-requested,"stdout_budget")
            calls+=1; requested+=len(raw)-offset
            n=os.write(1,raw[offset:]); need(0<n<=len(raw)-offset,"stdout_short_zero")
            offset+=n
    except BaseException:
        return 1
    return code
if __name__=="__main__":
    raise SystemExit(main())
