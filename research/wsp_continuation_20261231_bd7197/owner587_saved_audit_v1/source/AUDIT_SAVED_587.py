#!/usr/bin/env python3
"""Independent saved-byte audit. Never loads a task module, SDK, VM or ELF."""
import time
START=time.monotonic()
import collections,encodings.cp437,zlib,binascii,hashlib,io,json,os,resource,signal,sqlite3,stat,struct,sys,traceback,zipfile
from pathlib import Path
TASKS=Path("/home/qian-qi/HeptaRuntimeTasks")
SOURCE=TASKS/"wsp-target-word-owner587-bd719729-v3"
META=Path(str(SOURCE)+".metadata_once")
RUN=Path(str(SOURCE)+".DIRECT_RIDGE_once")
ARCHIVE=TASKS/"wsp-target-word-owner587-v3-custody-bd719729-v1/OWNER587_V3_COMPLETE_ORIGINALS.private.zip"
OUT=TASKS/"wsp-target-word-owner587-v3-independent-audit-bd719729-v1"
ZIP_BYTES=13671012
ZIP_SHA="2599fd4a29c06d5a09c52ed0023f6f2f74a7f7407f2223e02c109971c6b1d67e"
INDEX_SHA="1431551970a2568e12bdb2f656b626a03fd8c262568f024b499a60b57b293f0a"
RESULT_SHA="a24c70f739b3031d87a7ba4eb206d9200849532164396c79021266261f1e3698"
OUTER_SHA="13eb79b58f4af1f95011bc8a7cc73b1fd63edc4a7d3af9090007b75094824ff2"
ROOT_OBS_SHA="0b400be161be0e5af5efc5ee790ed27c7fae575ce75161e4c9df98339fdcba99"
FREEZE_SHA="c74b5ed639c05f31d97697f5d58b5b8f3f7efaffb78f30c17253a8c9a4462740"
COUNT=collections.Counter()
DEADLINE=START+55
READ_CAP=256*1024*1024
TABLES=("artifacts","profiles","contexts","requests","costs","cursors","slots","versions","leases","execution_budgets")
K=5764607523034235
LAYERS=(("scorer.1","scorer_1",589824),("scorer.3","scorer_3",768),("act_head.2","act_head_2",512))
PARENT_SHA={"scorer.1":"741ead2a4b64e46c5d08511aee1a7b4ba8e476a97d95b25e8f4352bfdb5ad26b",
 "scorer.3":"e24759b2dfe6a7ebe00455aee6d4a81f533ebf517aa8aec2010ad312c343e929",
 "act_head.2":"1c6eb4f79ccd9167befead4ee916584039d2a58d9551c4965eb01c815d7baff3"}
CANDIDATE_SHA={"scorer.1":"1611e41cdb8a85df408445784c4722cc3dae39cd44090f27ea8b4ddcbdc72326",
 "scorer.3":"15b60a871e7620483cae221c8dc51e02e33bf0a1fc83602e9bd8f5426a46a72b",
 "act_head.2":"00b394aa141ee1855fe604116181a788ab18e44690ddf83bf676db83b164e3b0"}
CHILD_SHA="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
CANDIDATE_ADAPTER_SHA="02c7c02a25a8326ebc491ac0e3d96f202359c561bee89feec25ad152e4132d86"
def need(v,c):
    if not v:raise ValueError(c)
def due():
    need(time.monotonic()<DEADLINE,"AUDIT_ORIGINAL_DEADLINE")
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def stable(st):
    need(stat.S_ISREG(st.st_mode),"REGULAR_FILE")
    return(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def create(name,b):
    p=OUT/name
    need(not Path(name).is_absolute() and ".." not in Path(name).parts and len(b)<=16*1024**2,
         "BOUNDED_NEW_OUTPUT")
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return{"path":str(p),"bytes":len(b),"sha256":sha(b)}
def safe_name(n):
    p=Path(n)
    need(type(n)is str and n and not p.is_absolute() and ".." not in p.parts and
         p.as_posix()==n and "\\" not in n,"SAFE_ZIP_NAME")
    return n
def guard(event,args):
    if event in ("socket.connect","subprocess.Popen","os.system","os.exec","os.posix_spawn"):
        raise PermissionError("READONLY_AUDIT_NO_PROCESS_OR_NETWORK")
    if event=="import" and args and str(args[0]).split(".")[0] in {
       "torch","numpy","scipy","hepta","random","secrets","ctypes"}:
        raise PermissionError("NO_NUMERIC_MODEL_SDK_OR_ENTROPY_IMPORT")
    if event!="open" or not args or not isinstance(args[0],(str,bytes,os.PathLike)):return
    p=Path(os.fsdecode(args[0]));mode=args[1] if len(args)>1 else None;flags=args[2] if len(args)>2 else 0
    writing=(isinstance(mode,str) and any(x in mode for x in "wax+")) or (
      isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
    need(p.is_absolute() and str(p)==os.path.normpath(str(p)),"ABSOLUTE_AUDIT_PATH")
    if p==ARCHIVE:need(not writing,"ORIGINAL_ARCHIVE_READ_ONLY");return
    if p.is_relative_to(OUT):return
    if p==OUT.parent and not writing and isinstance(flags,int) and flags&os.O_DIRECTORY:return
    raise PermissionError("AUDIT_INPUT_PATH_NOT_BOUND")
class Evidence:
    def __init__(self):
        need(ARCHIVE.resolve()==ARCHIVE,"ARCHIVE_NO_SYMLINK")
        self.before=stable(ARCHIVE.stat(follow_symlinks=False))
        need(self.before[2]==ZIP_BYTES,"ZIP_SIZE")
        self.stream=ARCHIVE.open("rb");h=hashlib.sha256()
        for b in iter(lambda:self.stream.read(1048576),b""):h.update(b);COUNT["archive_hash_bytes"]+=len(b);due()
        need(h.hexdigest()==ZIP_SHA,"ZIP_ORIGINAL_SHA")
        self.stream.seek(0);self.z=zipfile.ZipFile(self.stream)
        infos=self.z.infolist()
        need(len(infos)==2644 and len({x.filename for x in infos})==2644,"EXACT2644MEMBERS")
        self.names={safe_name(x.filename):x for x in infos}
        for x in infos:
            need(not x.is_dir() and stat.S_ISREG(x.external_attr>>16) and not x.flag_bits&1
                 and 0<=x.file_size<=16*1024**2,"REGULAR_BOUNDED_ZIP_MEMBER")
        raw=self.raw_member("custody/CUSTODY_INDEX.private.json")
        need(len(raw)==1501163 and sha(raw)==INDEX_SHA,"CUSTODY_INDEX_RAW")
        self.index=json.loads(raw);rows=self.index["originals"]
        need(self.index["original_count"]==len(rows)==2641 and
             self.index["original_bytes"]==sum(x["bytes"] for x in rows)==43371683,"ORIGINAL_COUNTS")
        self.by_path={x["path"]:x for x in rows}
        need(len(self.by_path)==len(rows) and len({x["member"] for x in rows})==len(rows),"UNIQUE_PATH_MEMBERS")
        self.expected={safe_name(x["member"]):x for x in rows}
        extras=set(self.names)-set(self.expected)
        need(extras=={"custody/CUSTODY_INDEX.private.json","custody/EXPORTER.py","custody/ROOT_CONFIG.private.json"},
             "ONLY_THREE_CUSTODY_EXTRAS")
        for name,x in self.expected.items():
            due();raw=self.raw_member(name)
            need(len(raw)==x["bytes"] and sha(raw)==x["sha256"],"ORIGINAL_MEMBER_RAW_SHA")
            COUNT["original_members_checked"]+=1
        for name in extras:self.raw_member(name)
        COUNT["ZIP_members_CRC_checked"]=2644
    def raw_member(self,name):
        raw=self.z.read(self.names[name]);COUNT["uncompressed_member_read_bytes"]+=len(raw)
        need(COUNT["uncompressed_member_read_bytes"]<=READ_CAP,"AUDIT_READ_CAP")
        return raw
    def raw(self,p,digest=None,size=None):
        row=self.by_path.get(str(p));need(row is not None,"EXACT_ARCHIVED_ORIGINAL_PATH")
        raw=self.raw_member(row["member"])
        need(sha(raw)==row["sha256"] and len(raw)==row["bytes"],"MEMBER_RECHECK")
        if digest is not None:need(sha(raw)==digest,"ADDITIONAL_FIXED_SHA")
        if size is not None:need(len(raw)==size,"ADDITIONAL_FIXED_SIZE")
        return raw
    def obj(self,p,digest=None,size=None):return json.loads(self.raw(p,digest,size))
    def descriptor(self,d):
        need(type(d)is dict and {"path","bytes","sha256"}<=set(d),"DESCRIPTOR_FIELDS")
        return self.raw(d["path"],d["sha256"],d["bytes"])
    def close(self):
        self.z.close();self.stream.close()
        need(stable(ARCHIVE.stat(follow_symlinks=False))==self.before,"ORIGINAL_ARCHIVE_FINAL_IDENTITY")

def source_and_terminals(e):
    freeze=e.obj(SOURCE/"SOURCE_FREEZE.json",FREEZE_SHA,11014)
    need(freeze["file_count"]==len(freeze["files"])==58,"58_SOURCE_BINDINGS")
    for d in freeze["files"]:
        safe_name(d["path"]);e.raw(SOURCE/d["path"],d["sha256"],d["bytes"])
    delivery=e.obj(SOURCE/"SOURCE_DELIVERY_MANIFEST.json")
    need(delivery["file_count_excluding_manifest"]==len(delivery["files"])==64,"65_DELIVERY_IDENTITIES")
    for d in delivery["files"]:
        safe_name(d["path"]);e.raw(SOURCE/d["path"],d["sha256"],d["bytes"])
    r=e.obj(RUN/"phase/RESULT.private.json",RESULT_SHA,23816)
    o=e.obj(RUN/"external/EXTERNAL_TERMINAL.private.json",OUTER_SHA,1844)
    obs=e.obj(SOURCE/"ROOT_TOOL_OBSERVATIONS.private.json",ROOT_OBS_SHA,18305)
    s=obs["science"]["status"]
    need(s["job_id"]=="1a2d2a52e84-5600-1a45" and s["state"]=="succeeded"
      and s["exit_code"]==0 and s["timed_out"] is False and s["output_complete"] is True
      and s["output_durable"] is True and s["terminal_publication_confirmed"] is True,"PROVIDER_TERMINAL")
    need(o["status"]=="completed" and o["worker_exit_code"]==0 and o["owner_success_exit_planned"]==0
      and o["deadline_pass"] is True and o["worker_observed_WNOWAIT"] is True and o["worker_reaped"] is True
      and o["owned_group_cleanup_once"] is True and o["all_target_children_known_terminal"] is True,"OWNER_TERMINAL")
    need(r["schema"]=="hepta.target-word.original-owner587.result.v1"
      and r["status"]=="completed_always_restored_587"
      and r["source_input_environment_postcheck"] is True and r["counts_finalized"] is True,"TYPED_RESULT")
    expected={"total_native_calls":587,"parameter_native_calls":5,"norm_native_calls":582,
      "original_norm_calls":1,"original_full_effective_calls":3,"complete_F32_word_pairs":591104,
      "host_integer_page_references":578,"host_integer_merge_references":4,"new_parameter_leases":2,
      "new_norm_leases":2,"new_owner_epoch_delta":2,"new_owner_generation_delta":0,
      "new_compiler_calls":0,"new_VM_cases":0,"model_forward_calls":0,"training_steps":0,
      "new_candidate_selection":0,"production_adoption_count":0,"native_acceptance_calls":0,"scientific_sampler_calls":0}
    for name,n in expected.items():need(type(r[name]) is int and r[name]==n,"DECLARED_COUNT_"+name)
    need(all(r[x] is True for x in ("all_new_leases_released","all_original_adapter_bytes_restored",
      "private_receiver_state_restored")),"RESTORATION_FLAGS")
    cfg=json.loads(e.descriptor(r["phase_config"]));meta=json.loads(e.descriptor(r["current_metadata"]))
    need(cfg["source_root"]==str(SOURCE) and cfg["run_root"]==str(RUN)
      and cfg["selection"]=="DIRECT_RIDGE" and cfg["template_only"] is False,"EXACT_CONFIG")
    need(meta["metadata_pass"] is True and meta["source_freeze_sha256"]==FREEZE_SHA
      and meta["current_store_bindings"]==cfg["current_store_bindings"]
      and meta["target_word_ir"]==cfg["target_word_ir"],"ACTUAL_METADATA")
    for x in ("SDK_constructors","SDK_imports","adapter_binary_arrays_decoded","model_calls","native_calls"):
        need(meta[x]==0,"METADATA_ZERO_"+x)
    e.descriptor(r["root_admission"]);e.descriptor(r["source_freeze"])
    need(o["run_config_sha256"]==r["phase_config"]["sha256"]
      and o["root_admission_sha256"]==r["root_admission"]["sha256"],"COMBINED_ADMISSION")
    cgfile=json.loads(e.descriptor(r["actual_cgroup_observation_file"]))
    cg=r["actual_cgroup_observation"]
    need(cgfile["observed"]==cg and cgfile["observation_point"]==
      "CHECK_PASSED_BEFORE_BASELINES_CONTROLLER_IMPORT_AND_SDK","EARLY_SAVED_CGROUP_RECORD")
    need(cg["cpu_max"]==["100000","100000"] and cg["memory_max"]=="1073741824"
      and cg["nice"]==15,"SAVED_CGROUP_VALUES")
    COUNT["source_freeze_members_checked"]=58;COUNT["delivery_members_checked"]=64
    return r,o,cfg,meta

def snapshot_database(e,label,when,path):
    raw=e.raw(path);saved=create("SQL_SAVED/"+label+"."+when+".sqlite3",raw)
    p=Path(saved["path"]);db=sqlite3.connect("file:"+str(p)+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        need(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"SAVED_SQL_INTEGRITY")
        names={x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        wanted=("head","versions","operations") if label=="owner" else TABLES
        need(names==(set(wanted) if label=="owner" else set(wanted)|{"sqlite_sequence"}),"SQL_TABLES")
        state={}
        for table in wanted:
            due();info=list(db.execute("PRAGMA table_info("+table+")"));cols=[x[1] for x in info]
            keys=[x[1] for x in sorted((x for x in info if x[5]),key=lambda x:x[5])]
            need(keys and len(cols)==len(set(cols)),"SQL_KEY_COLUMNS")
            rows=[dict(zip(cols,tuple(x))) for x in db.execute("SELECT * FROM "+table)]
            need(len(rows)<=12000,"SQL_ROW_CAP")
            rows.sort(key=lambda x:tuple(str(x[k]) for k in keys))
            need(len({tuple(x[k] for k in keys) for x in rows})==len(rows),"SQL_UNIQUE_KEYS")
            state[table]={"columns":cols,"primary_key":keys,"rows":rows}
        seq={} if label=="owner" else dict(db.execute("SELECT name,seq FROM sqlite_sequence"))
    finally:db.close()
    need(p.read_bytes()==raw,"READONLY_SQL_COPY_UNCHANGED")
    COUNT["saved_SQL_databases_checked"]+=1
    return state,seq,saved

def table_keys(t):
    return {tuple(r[k] for k in t["primary_key"]):r for r in t["rows"]}

def artifact_bytes(states,cache,label,reference,kind=None):
    need(type(reference) is dict and set(reference)=={"id","sha256","uri"},"EXACT_ARTIFACT_REFERENCE")
    row=states[label]["artifacts_by_id"].get(reference["id"])
    need(row is not None and {k:row[k] for k in ("id","sha256","uri")}==reference,"ISSUED_SQL_ARTIFACT")
    if kind is not None:need(row["kind"]==kind,"SQL_ARTIFACT_KIND")
    data=cache[(label,row["sha256"])]
    need(sha(data)==row["sha256"],"RETAINED_RAW_ARTIFACT_SHA")
    return data,json.loads(row["metadata"])

def check_sql(e,r,cfg):
    states={};summary={};cache={}
    closed=json.loads(e.descriptor(r["closed_three_store_custody"]))
    need(closed["file_count"]==len(closed["files"])==1356 and
      closed["bytes"]==sum(d["bytes"] for d in closed["files"])==17045297,"CLOSED_THREE_STORE_COUNTS")
    for d in closed["files"]:e.descriptor(d)
    for label in ("parameter","norm","owner"):
        bp=RUN/"phase/SQL_BEFORE"/(label+".private.sqlite3")
        ap=RUN/"phase/RETAINED_STORES_AFTER.private"/("owner.sqlite" if label=="owner" else label+"/state.sqlite3")
        a,sa,ad=snapshot_database(e,label,"before",bp);z,sz,zd=snapshot_database(e,label,"after",ap)
        want=cfg["current_store_bindings"][label]
        need(ad["sha256"]==want["SQL"]["sha256"] and ad["bytes"]==want["SQL"]["bytes"],"CURRENT_SQL_BASELINE")
        need(json.loads(e.descriptor(want["logical_rows"]))=={"tables":a,"sqlite_sequence":sa},"BEFORE_LOGICAL_ROWS")
        need(set(sa)==set(sz) and all(type(sz[k]) is int and sz[k]>=v for k,v in sa.items()),"MONOTONE_SEQUENCE")
        added={}
        for table in a:
            need(a[table]["columns"]==z[table]["columns"] and a[table]["primary_key"]==z[table]["primary_key"],
              "UNCHANGED_SQL_SCHEMA")
            old,new=table_keys(a[table]),table_keys(z[table])
            if label=="owner" and table=="head":continue
            need(all(k in new and new[k]==v for k,v in old.items()),"EVERY_OLD_SQL_ROW_EQUAL")
            added[table]=[v for k,v in new.items() if k not in old]
        states[label]={"before":a,"after":z,"added":added}
        if label=="owner":
            check_owner_sql(e,r,cfg,states[label])
            summary[label]={"generation_delta":0,"epoch_delta":2,"new_completed_operations":2,
              "old_versions_and_operations_equal":True,"raw_before_sha256":ad["sha256"],"raw_after_sha256":zd["sha256"]}
            continue
        leases=r["parameter_leases"] if label=="parameter" else r["numeric_fact"]["original_complete_result"]["new_leases"]
        need(len(added["leases"])==2 and {x["id"] for x in added["leases"]}=={x["id"] for x in leases.values()}
          and all(x["active"]==0 for x in z["leases"]["rows"]),"TWO_FRESH_INACTIVE_LEASES")
        for lease in leases.values():
            row=next(x for x in z["leases"]["rows"] if x["id"]==lease["id"])
            need(row["slot"]==lease["slot"] and str(row["generation"])==lease["generation"]
              and json.loads(row["artifact"])==lease["artifact"],"REAL_SQL_LEASE_BINDING")
        base={"contexts":0,"cursors":0,"slots":0,"versions":0,"execution_budgets":0}
        exact=dict(base,artifacts=8,profiles=0,requests=0,costs=0,leases=2) if label=="parameter" else (
              dict(base,artifacts=1166,profiles=1,requests=6,costs=8,leases=2))
        need({k:len(v) for k,v in added.items()}==exact,"EXACT_SQL_ADDITIONS")
        reported=r["parameter_SQL_added_rows"] if label=="parameter" else (
          r["numeric_fact"]["original_complete_result"]["SQL_transition"]["added_row_counts"])
        need(reported==exact,"PRODUCER_SQL_COUNTS_AGREE")

        if label=="norm":
            allowed={"profile","discovery","input","invocation-buffer"}
            need(all(x["state"]=="completed" and x["response"] is not None and
              x["tool"] in ("hia_describe","hia_read","hia_artifact") for x in added["requests"]),"READ_CAPTURE_REQUESTS_ONLY")
            need(all(x["status"]=="completed" and x["tool"] in ("hia_describe","hia_read","hia_artifact")
              for x in added["costs"]),"READ_CAPTURE_COSTS_ONLY")
            logical=r["numeric_fact"]["original_complete_result"]["SQL_transition"]["after_logical_rows"]
        else:
            allowed={"profile","discovery","invocation-buffer","wsp-f32-paged-candidate","wsp-native-complete-restoration",
              "pocket-native-scorer3-complete-adapter","pocket-native-scorer3-complete-restoration"}
            logical=r["parameter_SQL_after"]
        need(all(x["kind"] in allowed for x in added["artifacts"]),"DECLARED_ARTIFACT_KINDS_ONLY")
        need(json.loads(e.descriptor(logical))==z,"SAVED_AFTER_LOGICAL_ROWS_AGREE")
        byid={x["id"]:x for x in z["artifacts"]["rows"]};states[label]["artifacts_by_id"]=byid
        for digest in sorted({x["sha256"] for x in byid.values()}):
            path=RUN/"phase/RETAINED_STORES_AFTER.private"/label/"artifacts"/digest
            cache[(label,digest)]=e.raw(path,digest)
        COUNT["artifact_rows_checked"]+=len(byid)
        summary[label]={"before_counts":{k:len(v["rows"]) for k,v in a.items()},
          "after_counts":{k:len(v["rows"]) for k,v in z.items()},"added_counts":exact,
          "old_rows_equal":True,"all_leases_inactive":True,"sequence_monotone":True,
          "raw_before_sha256":ad["sha256"],"raw_after_sha256":zd["sha256"],"database_bytes_claimed_equal":False}
    return states,cache,summary

def check_owner_sql(e,r,cfg,state):
    a,z=state["before"],state["after"];added=state["added"]
    need(len(a["head"]["rows"])==len(z["head"]["rows"])==1 and
      a["head"]["rows"][0]["id"]==z["head"]["rows"][0]["id"]==1,"ONE_TYPED_OWNER_HEAD")
    before=json.loads(a["head"]["rows"][0]["body"]);after=json.loads(z["head"]["rows"][0]["body"])
    need(a["versions"]==z["versions"] and after["generation"]==before["generation"]
      and after["epoch"]==before["epoch"]+2,"OWNER_GENERATION_AND_EPOCH")
    for x in ("artifact","tensor_binding","byte_length"):need(before[x]==after[x],"RESTORED_HEAD_"+x)
    for head in (before,after):
        need(head["state"]=="ready" and head["reservation"] is None and head["pending_stage"] is None
          and head["candidate_artifact"] is None,"READY_CLOSED_HEAD")
    need(len(added["operations"])==2 and {x["request_key"] for x in added["operations"]}==
      {cfg["stage_key"],cfg["decision_key"]} and all(x["phase"]=="complete" and x["reply"] is not None
      for x in added["operations"]),"TWO_COMPLETE_ORIGINAL_OPERATIONS")
    need(json.loads(e.descriptor(r["owner_SQL_after"]))==z,"OWNER_LOGICAL_REPORT_AGREES")
    state.update(head_before=before,head_after=after)

def one_observation(report,values,buffer_rows,artifact_sha):
    need(type(report) is dict and report["complete"] is True and report["completed_cases"]==1
      and report["measured_calls"]==report["planned_cases"]==report["repetitions"]==1
      and report["warmup"]==0 and report["artifact_sha256"]==artifact_sha,"ONE_PHYSICAL_MEASURED_CASE")
    need(len(report["observations"])==1,"ONE_SAVED_OBSERVATION")
    o=report["observations"][0]
    need(o["status"]=="returned" and o["mismatch"] is False and o["values"]==values,"NATIVE_OBSERVATION_RETURN")
    need(o.get("buffers",[])==buffer_rows,"NATIVE_OBSERVATION_BUFFER_IDENTITIES")

def check_norm_record(e,states,cache,index,ordinal,label,identity,source,expected,lease):
    d=index[ordinal-1]
    need(d["ordinal"]==ordinal and d["label"]==label and d["identity"]==identity,"EXACT_CALL_ORDER_AND_DOMAIN")
    raw=e.obj(RUN/"phase/native_records"/(f"{ordinal:04d}.RECEIPT.private.json"))
    need(raw==d and d["input_bytes"]==len(source) and d["input_sha256"]==sha(source)
      and d["expected_sha256"]==sha(expected) and d["exact_integer_reference_equal"] is True
      and d["readbuf_unchanged"] is True,"RECEIPT_INDEX_AND_INDEPENDENT_HASH")
    need(e.descriptor(d["output"])==expected,"FULL_SAVED_INTEGER_OUTPUT_BYTES")
    answer=d["native_reply"];summary=d["runner_summary"]
    need(answer["status"]=="returned" and answer["termination_confirmed"] is True
      and answer["values"]==[0] and answer["artifact"]==lease["artifact"]
      and answer["generation"]==lease["generation"],"RETURNED_RETAINED_NORM_LEASE")
    need(summary["complete"] is True and summary["termination_confirmed"] is True
      and summary["measured_calls"]==1 and summary["returncode"]==0 and summary["status"]=="returned",
      "PHYSICAL_NORM_RUNNER_TERMINAL")
    need(len(answer["buffers"])==2,"TWO_RETAINED_BUFFERS")
    observed=[]
    for j,kind,want in ((0,"readbuf",source),(1,"mutbuf",expected)):
        row=answer["buffers"][j]
        want_summary={"argument":j,"kind":kind,"byte_length":len(want),"sha256":sha(want)}
        need({k:row[k] for k in want_summary}==want_summary,"NATIVE_BUFFER_DIGEST")
        data,meta=artifact_bytes(states,cache,"norm",row["artifact"],"invocation-buffer")
        need(data==want and meta["lease"]==lease["id"] and meta["generation"]==lease["generation"]
          and meta["artifact"]==lease["artifact"] and meta["function"]==("dyadic_norm_page_v1" if label=="page"
          else "dyadic_norm_merge_v1") and meta["argument"]==j and meta["termination_confirmed"] is True,
          "ACTUAL_SQL_BUFFER_BYTES_AND_CALL_BINDING")
        observed.append(want_summary)
    one_observation(summary["report"],[0],observed,lease["artifact"]["sha256"])
    COUNT["saved_norm_native_records_checked"]+=1
    COUNT["reconstructed_norm_input_bytes"]+=len(source)
    COUNT["saved_norm_output_bytes_checked"]+=len(expected)

def f32_integer(word):
    exponent=(word>>23)&255;fraction=word&0x7fffff
    need(exponent!=255,"FINITE_F32_IMAGE_DOMAIN")
    value=fraction if exponent==0 else ((1<<23)|fraction)<<(exponent-1)
    return -value if word>>31 else value

def limbs(value,n):
    need(type(value) is int and 0<=value<1<<(64*n),"INTEGER_LIMB_DOMAIN")
    return [(value>>(64*j))&((1<<64)-1) for j in range(n)]

def page_bytes(n,s,d):
    return struct.pack("<20Q",int.from_bytes(b"DYNOUT01","little"),n,*limbs(s,9),*limbs(d,9))

def merge_bytes(n,mode,s,d):
    need(d>0 and 0<=s<1<<576 and d<1<<574,"FULL_MERGE_DOMAIN")
    q=60 if mode==1 else 61;left=s<<(2*q);right=d*K*K;passed=left<=right
    output=struct.pack("<48Q",int.from_bytes(b"DYNFIN01","little"),n,mode,1 if passed else 2,
      *limbs(s,9),*limbs(d,9),*limbs(left,12),*limbs(right,12),0,0)
    values={"S":str(s),"D":str(d),"q":q,"threshold_k":str(K),"left":str(left),"right":str(right),
      "decision":"PASS" if passed else "FAIL"}
    return output,values

def check_norm(e,r,states,cache):
    fact=r["numeric_fact"];reported=fact["original_complete_result"]
    capture=json.loads(e.descriptor(fact["capture"]))
    need(capture["selection"]=="DIRECT_RIDGE" and capture["original_cpu_gate_accepted"] is True
      and capture["restored_before_any_HIA_call"] is True and len(capture["images"])==6,"CAPTURE_SCOPE")
    images={};descriptors={};shapes={"scorer.1":[768,768],"scorer.3":[1,768],"act_head.2":[2,256]}
    for layer,slug,n in LAYERS:
        for role,hashes in (("parent",PARENT_SHA),("candidate",CANDIDATE_SHA)):
            found=[d for d in capture["images"] if d["layer"]==layer and d["role"]==role]
            need(len(found)==1,"ONE_COMPLETE_LAYER_ROLE");d=found[0]
            need(d["path"]==str(RUN/"phase/captured_images"/(slug+"."+role+".f32le"))
              and d["shape"]==shapes[layer] and d["words"]==n and d["bytes"]==4*n
              and d["dtype"]=="<f4" and d["layout"]=="C_CONTIGUOUS_LITTLE_ENDIAN_RAW_WORDS"
              and d["sha256"]==hashes[layer],"FULL_SIX_IMAGE_IDENTITIES")
            images[(layer,role)]=e.descriptor(d);descriptors[(layer,role)]=d
    need(capture["total_original_F32_image_bytes"]==4728832,"COMPLETE_IMAGE_BYTES")
    index=json.loads(e.descriptor(reported["call_index"]));need(len(index)==582,"EXACT_CALL_INDEX")
    leases=reported["new_leases"];all_pages=[];layers={};rows=[];ordinal=0;global_offset=0
    total_s=total_d=0;image_refs={}
    for layer,slug,n in LAYERS:
        parent=images[(layer,"parent")];candidate=images[(layer,"candidate")]
        local=[];sum_s=sum_d=0
        for offset in range(0,n,1024):
            due();count=min(1024,n-offset);ordinal+=1
            pw=struct.unpack_from("<"+str(count)+"I",parent,4*offset)
            ew=struct.unpack_from("<"+str(count)+"I",candidate,4*offset)
            s=d=0
            for old,new in zip(pw,ew):
                x,y=f32_integer(old),f32_integer(new);s+=(y-x)**2;d+=x*x
            COUNT["independent_F32_word_decodes"]+=2*count
            COUNT["independent_complete_word_pairs"]+=count
            source=struct.pack("<4Q",int.from_bytes(b"DYNPAGE1","little"),count,0,0)+b"".join(
              struct.pack("<II",old,new) for old,new in zip(pw,ew))
            expected=page_bytes(count,s,d);seen=index[ordinal-1]["identity"]
            refs={}
            for role,raw_image in (("parent",parent),("candidate",candidate)):
                ref=seen[role+"_input_artifact"];key=(layer,role)
                if key in image_refs:need(image_refs[key]==ref,"ONE_STABLE_IMAGE_REFERENCE")
                else:
                    raw,_=artifact_bytes(states,cache,"norm",ref,"input")
                    need(raw==raw_image,"FORMAL_CAPTURE_EQUALS_FULL_IMAGE");image_refs[key]=ref
                refs[role]=ref
            identity={"layer":layer,"shape":shapes[layer],"layer_word_offset":offset,
              "global_word_offset":global_offset+offset,"words":count,"page_in_layer":offset//1024,
              "parent_image":descriptors[(layer,"parent")],"candidate_image":descriptors[(layer,"candidate")],
              "parent_input_artifact":refs["parent"],"candidate_input_artifact":refs["candidate"],
              "parent_slice_sha256":sha(parent[4*offset:4*(offset+count)]),
              "candidate_slice_sha256":sha(candidate[4*offset:4*(offset+count)]),
              "packing":"32_BYTE_HEADER_THEN_P_i_E_i_F32LE_INTERLEAVED"}
            check_norm_record(e,states,cache,index,ordinal,"page",identity,source,expected,leases["page"])
            local.append(expected);all_pages.append(expected);sum_s+=s;sum_d+=d
            rows.append({"ordinal":ordinal,"kind":"page","layer":layer,"word_offset":offset,"words":count,
              "S":str(s),"D":str(d),"independent_output_sha256":sha(expected)})

        ordinal+=1;source=struct.pack("<4Q",int.from_bytes(b"DYNMRG01","little"),n,len(local),1)+b"".join(local)
        expected,value=merge_bytes(n,1,sum_s,sum_d)
        identity={"layer":layer,"words":n,"mode":1,"page_count":len(local),
          "ordered_page_sha256":[sha(x) for x in local],"original_binary64_threshold_bits":"3f747ae147ae147b",
          "independent_integer_reference_scope":"THIS_COMPLETE_LAYER"}
        check_norm_record(e,states,cache,index,ordinal,"merge",identity,source,expected,leases["merge"])
        value.update(words=n,pages=len(local));need(reported["layers"][layer]==value,"EXACT_LAYER_INTEGER_REPORT")
        layers[layer]=value;rows.append(dict(value,ordinal=ordinal,kind="merge",layer=layer,
          independent_output_sha256=sha(expected)))
        total_s+=sum_s;total_d+=sum_d;global_offset+=n
    need(global_offset==591104 and len(all_pages)==578 and ordinal==581,"EXHAUSTIVE_PAGES")
    source=struct.pack("<4Q",int.from_bytes(b"DYNMRG01","little"),591104,578,2)+b"".join(all_pages)
    expected,value=merge_bytes(591104,2,total_s,total_d);ordinal+=1
    identity={"layer":"GLOBAL","words":591104,"mode":2,"page_count":578,
      "ordered_page_sha256":[sha(x) for x in all_pages],"original_binary64_threshold_bits":"3f647ae147ae147b",
      "global_merges_original_578_page_records_not_layer_decisions":True}
    check_norm_record(e,states,cache,index,ordinal,"merge",identity,source,expected,leases["merge"])
    need(reported["global"]==value,"EXACT_GLOBAL_INTEGER_REPORT")
    rows.append(dict(value,ordinal=ordinal,kind="merge",layer="GLOBAL",independent_output_sha256=sha(expected)))
    passed=all(x["decision"]=="PASS" for x in layers.values()) and value["decision"]=="PASS"
    need(reported["exact_additional_gate_pass"]==passed and fact["exact_additional_gate_pass"]==passed,"EXACT_GATES_AGREE")
    need(COUNT["independent_F32_word_decodes"]==1182208 and COUNT["independent_complete_word_pairs"]==591104
      and COUNT["saved_norm_native_records_checked"]==582 and COUNT["reconstructed_norm_input_bytes"]==4932416
      and COUNT["saved_norm_output_bytes_checked"]==94016,"COMPLETE_INTEGER_ACCOUNTING")
    rowsfile=create("INDEPENDENT_INTEGER_ROWS.private.json",wire(rows))
    return {"layers":layers,"global":value,"all_582_full_outputs_equal":True,
      "six_raw_images_hashes_checked":True,"scope":"SAVED_COMPLETE_EFFECTIVE_IMAGES_591104_WORD_PAIRS",
      "arbitrary_images_native_refinement_proved":False,"saved_rows":rowsfile},capture

FACTOR_NAMES={"model.scorer.1.A","model.scorer.1.B","model.scorer.3.A",
              "model.scorer.3.B","model.act_head.2.A","model.act_head.2.B"}
A_NAME="model.scorer.3.A"
def adapter_parts(raw):
    need(len(raw)==9988,"COMPLETE_ADAPTER_9988_BYTES")
    hlen=struct.unpack_from("<Q",raw)[0];start=8+hlen
    need(start==472,"ORIGINAL_SAFETENSORS_HEADER_EXTENT")
    header=json.loads(raw[8:start]);need(set(header)==FACTOR_NAMES,"SIX_ORIGINAL_FACTORS")
    parts={};spans=[]
    for name,entry in header.items():
        shape=entry["shape"];lo,hi=entry["data_offsets"]
        need(entry["dtype"]=="F32" and type(shape) is list and len(shape)==2
          and all(type(n) is int and n>0 for n in shape),"ORIGINAL_FACTOR_FORMAT")
        need(type(lo) is int and type(hi) is int and 0<=lo<hi<=len(raw)-start
          and lo%4==hi%4==0 and hi-lo==4*shape[0]*shape[1],"EXACT_FACTOR_SPAN")
        data=raw[start+lo:start+hi]
        words=struct.unpack("<"+str(len(data)//4)+"I",data)
        need(all((w&0x7f800000)!=0x7f800000 for w in words),"FINITE_FACTOR_WORDS")
        COUNT["independent_adapter_word_checks"]+=len(words)
        parts[name]={"raw":data,"words":words,"shape":shape,"start":start+lo,"end":start+hi}
        spans.append((lo,hi))
    spans.sort();need(spans[0][0]==0 and spans[-1][1]==len(raw)-start
      and all(x[1]==y[0] for x,y in zip(spans,spans[1:])),"CONTIGUOUS_COMPLETE_FACTOR_COVERAGE")
    need(parts[A_NAME]["shape"]==[1,768] and parts["model.scorer.3.B"]["shape"]==[1,1]
      and parts["model.scorer.3.B"]["words"][0]&0x7fffffff!=0,"FIXED_NONZERO_B")
    return raw[:start],parts

def page_patch_result(raw,output):
    need(len(raw)>=64,"PARAMETER_PAGE_HEADER")
    magic,version,n,changes,dtype,a,b,c=struct.unpack_from("<8Q",raw)
    need((magic,version,dtype,a,b,c)==(int.from_bytes(b"HPF32PG1","little"),1,32,0,0,0)
      and n==768 and changes==768 and len(raw)==18496 and len(output)==3072,"FIXED_PARAMETER_PAGE_DOMAIN")
    observed=struct.unpack_from("<768I",raw,64);expected=struct.unpack_from("<768I",raw,64+3072)
    need(observed==expected and all((w&0x7f800000)!=0x7f800000 for w in observed),"EXACT_INITIAL_WORD_GUARD")
    edits=[];current=list(observed)
    for j in range(changes):
        i,old,new=struct.unpack_from("<QII",raw,64+6144+16*j)
        need(i==j and old==current[i] and (new&0x7f800000)!=0x7f800000,"EXACT_ORDERED_PATCH_WORD")
        edits.append([i,old,new]);current[i]=new
    computed=struct.pack("<768I",*current)
    need(computed==output,"INDEPENDENT_PARAMETER_PAGE_OUTPUT")
    COUNT["saved_parameter_pages_checked"]+=1
    COUNT["independent_parameter_patch_triples"]+=changes
    return struct.pack("<768I",*observed),computed,edits

def check_parameter(e,r,states,cache,capture):
    child=cache[("parameter",CHILD_SHA)];candidate=cache[("parameter",CANDIDATE_ADAPTER_SHA)]
    h,a=adapter_parts(child);ch,b=adapter_parts(candidate);plan=capture["fixed_plan"]
    need(h==ch and plan["tensor_name"]==A_NAME and plan["selected_adapter_name"]=="DIRECT_RIDGE"
      and plan["starting_child_adapter_sha256"]==CHILD_SHA
      and plan["selected_adapter_sha256"]==CANDIDATE_ADAPTER_SHA,"FROZEN_COMPLETE_CANDIDATE")
    lo,hi=a[A_NAME]["start"],a[A_NAME]["end"]
    need([lo,hi]==plan["a_span"]==[6912,9984] and child[:lo]==candidate[:lo] and child[hi:]==candidate[hi:],
      "ONLY_ORIGINAL_A_SPAN_DIFFERS")
    need(plan["safetensors_header"]=={"bytes":len(h),"sha256":sha(h)}
      and plan["fixed_factor"]=={"bytes":4,"sha256":sha(a["model.scorer.3.B"]["raw"])},"FIXED_HEADER_AND_B")
    for name in FACTOR_NAMES-{A_NAME}:
        need(a[name]["raw"]==b[name]["raw"] and plan["other_five_factors"][name]==
          {"shape":a[name]["shape"],"bytes":len(a[name]["raw"]),"sha256":sha(a[name]["raw"])},"FIVE_OTHER_FACTORS_EQUAL")
    old_a,new_a=a[A_NAME]["raw"],b[A_NAME]["raw"]
    edits=[[i,x,y] for i,(x,y) in enumerate(zip(a[A_NAME]["words"],b[A_NAME]["words"])) if x!=y]
    need(len(edits)==plan["changed_words"]==768 and sha(canon(edits)+b"\n")==plan["write_set_sha256"]
      and sha(old_a)==plan["initial_sha256"] and sha(new_a)==plan["selected_a_sha256"],"EXACT_768_WORD_WRITE_SET")
    need(sha(canon(plan)+b"\n")==r["numeric_fact"]["full_fixed_plan_binding_sha256"],"COMPLETE_PLAN_IDENTITY")
    sealed=states["owner"]["head_before"]["tensor_binding"]
    changed={"numeric_contract_id","numeric_contract_sha256"}
    need(set(sealed)==set(plan)|{"independent_admission_sha256"}
      and all(sealed[k]==v for k,v in plan.items() if k not in changed),"ORIGINAL_SEALED_HEAD_PLAN")
    need(plan["parent_effective_anchor_sha256"]==PARENT_SHA["scorer.3"]
      and plan["original_parent_adapter_sha256"]=="52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"
      and plan["base_model_sha256"]=="9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
      and plan["parent_snapshot_manifest_sha256"]=="1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac",
      "ORIGINAL_PARENT_CHILD_BASE_THREE_ANCHORS")
    need(plan["production_applied"] is False and plan["inference_equivalence_attested"] is False
      and plan["budget"]["basis"]=="ORIGINAL_PARENT_FULL_EFFECTIVE_F32_MATRICES_NOT_A_FACTOR","BUDGET_SCOPE")
    need(struct.pack(">d",plan["budget"]["per_layer_relative_l2"]).hex()=="3f747ae147ae147b"
      and struct.pack(">d",plan["budget"]["global_relative_l2"]).hex()=="3f647ae147ae147b","ORIGINAL_THRESHOLD_WORDS")

    cfg=json.loads(e.descriptor(r["phase_config"]));irraw=e.descriptor(cfg["target_word_ir"]);ir=json.loads(irraw)
    need(irraw==canon(ir) and ir["schema"]=="hepta.pocket.scorer3.target-word-ir.v1"
      and ir["selection"]=="DIRECT_RIDGE" and ir["stage_key"]==cfg["stage_key"]
      and ir["expected_head"]==states["owner"]["head_before"],"EXACT_SAVED_IR_AND_COMPLETE_CURRENT_HEAD")
    need(ir["edits"]==edits and ir["owner_write_set_sha256"]==sha(canon(edits))
      and ir["fixed_plan_write_set_sha256"]==sha(canon(edits)+b"\n")
      and ir["factor"]=={"name":A_NAME,"dtype":"f32le","shape":[1,768],"bytes":3072,
        "adapter_byte_span":[lo,hi]},"TARGET_WORD_IR_MATCHES_ACTUAL_NATIVE_PAGE")
    need(ir["starting_child_adapter_sha256"]==CHILD_SHA
      and ir["selected_adapter_sha256"]==CANDIDATE_ADAPTER_SHA
      and ir["candidate_a_sha256"]==sha(new_a) and ir["numeric_contract_sha256"]==sealed["numeric_contract_sha256"]
      and ir["mode"]=="buffer" and ir["always_restore"] is True
      and ir["production_adoption_admitted"] is False,"IR_NEGATIVE_ONLY_ORIGINAL_NUMERIC_CONTRACT")

    logs=r["parameter_backend_log"];need(len(logs)==5,"FIVE_PARAMETER_CALLS")
    leases=r["parameter_leases"];outputs=[];page_outputs=[]
    for j,log in enumerate(logs):
        due();label="page" if j in (0,3) else "transition";lease=leases[label];reply=log["result"]
        expected_value=(0,1,5,0,6)[j]
        need(log["native_calls"]==1 and log["mode"]=="buffer" and reply["status"]=="returned"
          and reply["termination_confirmed"] is True and reply["values"]==[expected_value]
          and reply["artifact"]==lease["artifact"] and reply["generation"]==lease["generation"],
          "FIXED_ORIGINAL_PARAMETER_RETURN")
        if label=="page":
            need(len(reply["buffers"])==2,"PARAMETER_BORROWED_BUFFERS")
            values=[]
            for arg,kind in ((0,"readbuf"),(1,"mutbuf")):
                row=reply["buffers"][arg];data,meta=artifact_bytes(states,cache,"parameter",row["artifact"],"invocation-buffer")
                need(row["argument"]==arg and row["kind"]==kind and row["byte_length"]==len(data)
                  and row["sha256"]==sha(data) and meta["lease"]==lease["id"]
                  and meta["generation"]==lease["generation"] and meta["artifact"]==lease["artifact"]
                  and meta["function"]=="wsp_f32_page_stage_v1" and meta["argument"]==arg
                  and meta["termination_confirmed"] is True,"PARAMETER_RETAINED_BUFFER_BINDING")
                values.append(data)
            before,after,actual_edits=page_patch_result(*values)
            if j==0:need(before==old_a and after==new_a and actual_edits==edits,"FORWARD_SAVED_WORDS")
            else:need(before==new_a and after==old_a and actual_edits==[[i,y,x] for i,x,y in edits],"EXACT_INVERSE_WORDS")
            page_outputs.append(after)
        else:need(not reply.get("buffers"),"SCALAR_TRANSITION_NO_BUFFER")
        COUNT["saved_parameter_native_returns_checked"]+=1
        outputs.append({"ordinal":j+1,"kind":label,"return":expected_value})
    for kind,want,desired_a in (("pocket-native-scorer3-complete-adapter",candidate,new_a),
                               ("pocket-native-scorer3-complete-restoration",child,old_a)):
        found=[x for x in states["parameter"]["added"]["artifacts"] if x["kind"]==kind]
        need(len(found)==1,"ONE_NEW_COMPLETE_ADAPTER_PER_ROLE")
        ref={k:found[0][k] for k in ("id","sha256","uri")}
        data,meta=artifact_bytes(states,cache,"parameter",ref,kind)
        actual_a,_=artifact_bytes(states,cache,"parameter",meta["native_a_artifact"])
        need(data==want and actual_a==desired_a and data[lo:hi]==actual_a
          and child[:lo]+actual_a+child[hi:]==data,"FULL_CONTAINER_FROM_ACTUAL_NATIVE_A")
    restored,_=artifact_bytes(states,cache,"parameter",states["owner"]["head_after"]["artifact"])
    need(restored==old_a and page_outputs==[new_a,old_a],"FINAL_ORIGINAL_A_HEAD_AND_RAW_INVERSE")
    observation=json.loads(e.descriptor(capture["same_image_observation"]))
    for key in ("original_norm_unchanged","same_call_full_effective_tensor_returns",
                "parent_before_after_raw_identical","private_A_pointer_unchanged",
                "all_six_factors_base_bias_parent_restored","concurrent_private_tensor_mutation_excluded"):
        need(observation[key] is True,"SAVED_PRIVATE_RESTORATION_ATTESTATION_"+key)
    need(observation["observer_recomputes_effective"] is False and observation["NN_constructors"]==0
      and observation["forward_calls"]==0 and observation["new_HIA_native_calls"]==0
      and observation["production_applied"] is False,"CAPTURE_NO_FORWARD_OR_NEW_NATIVE")
    cpu_report=json.loads(e.descriptor(capture["original_norm_report"]))
    need(cpu_report["within_profile"] is True and r["numeric_fact"]["original_cpu_gate_pass"] is True,
      "SAVED_ORIGINAL_CPU_GATE_REPORT")
    return {"parameter_call_outputs":outputs,"forward_and_inverse_word_edits_each":768,
      "complete_container_bytes":9988,"complete_child_sha256":CHILD_SHA,
      "selected_complete_adapter_sha256":CANDIDATE_ADAPTER_SHA,"other_five_factors_unchanged":True,
      "native_output_bytes_independently_read":True,"complete_container_restore_independently_checked":True,
      "private_receiver_restore_checked_by_saved_source_attestation_not_reexecuted":True,
      "original_CPU_norm_report_reexecuted":False,"live_model_pointer_patch_claimed":False}

def check_journal(e,r,norm):
    data=e.raw(RUN/"phase/SDK_CALLS.private.jsonl",
      "aed722ab7925b9898c37738e3e3a6ca0593550ed526926119868427ac112eeb0",2736255)
    need(data.endswith(b"\n") and b"\n\n" not in data,"DURABLE_JSONL_FRAMING")
    events=[json.loads(x) for x in data.splitlines()]
    need(all(type(x) is dict and type(x.get("event")) is str for x in events),"TYPED_JOURNAL_EVENTS")
    buckets={};hist={}
    for pos,event in enumerate(events):
        name=event["event"];hist[name]=hist.get(name,0)+1
        buckets.setdefault(name,[]).append((pos,event))
    index=json.loads(e.descriptor(r["numeric_fact"]["original_complete_result"]["call_index"]))
    need(len(index)==582,"EXACT_JOURNAL_RECORD_INDEX")
    for name in ("INVOKE_INTENT","INVOKE_RETURN","RUNNER_ENTRY","RUNNER_RETURN"):
        need(len(buckets.get(name,[]))==582,"582_JOURNAL_"+name)
    for i,d in enumerate(index):
        due();ip,intent=buckets["INVOKE_INTENT"][i];ep,entry=buckets["RUNNER_ENTRY"][i]
        xp,ret=buckets["RUNNER_RETURN"][i];rp,reply=buckets["INVOKE_RETURN"][i]
        need(ip<ep<xp<rp and all(x["ordinal"]==i+1 for x in (intent,entry,ret,reply)),
          "MATCHED_ORDERED_NORM_INVOCATION")
        if i:need(buckets["INVOKE_RETURN"][i-1][0]<ip,"SERIAL_NONOVERLAPPING_NORM_INVOCATIONS")
        lease=r["numeric_fact"]["original_complete_result"]["new_leases"][d["label"]]
        need(intent["label"]==d["label"] and intent["lease"]==lease and intent["identity"]==d["identity"]
          and intent["input_bytes"]==d["input_bytes"] and intent["input_sha256"]==d["input_sha256"]
          and intent["independent_expected_sha256"]==d["expected_sha256"]
          and intent["initial_output_sha256"]==sha(bytes([0xa5])*d["output"]["bytes"]),
          "JOURNAL_FIXED_NORM_INPUT_AND_SENTINEL")
        need(entry["kind"]=="native" and entry["input_sha256"]==d["input_sha256"]
          and entry["function"]==("dyadic_norm_page_v1" if d["label"]=="page" else "dyadic_norm_merge_v1")
          and ret["summary"]==d["runner_summary"] and reply["answer"]==d["native_reply"],
          "JOURNAL_EQUALS_DURABLE_NATIVE_RECORD")
    for name in ("PARAMETER_RUNNER_ENTRY","PARAMETER_RUNNER_RETURN"):
        need(len(buckets.get(name,[]))==5,"FIVE_JOURNAL_"+name)
    for i,log in enumerate(r["parameter_backend_log"]):
        ep,entry=buckets["PARAMETER_RUNNER_ENTRY"][i];rp,ret=buckets["PARAMETER_RUNNER_RETURN"][i]
        operation=("stage","stage","restore","restore","postcommit")[i]
        function="wsp_f32_page_stage_v1" if i in (0,3) else "wsp_transition"
        need(ep<rp and all(x["ordinal"]==i+1 and x["operation"]==operation and x["function"]==function
          for x in (entry,ret)) and ret["termination_confirmed"] is True
          and ret["full_success"] is True and ret["measured_calls"]==1,"PARAMETER_PHYSICAL_RETURN_PAIR")
        if i:need(buckets["PARAMETER_RUNNER_RETURN"][i-1][0]<ep,"PARAMETER_SERIAL_ORDER")
        reply=log["result"]
        buffers=[{k:b[k] for k in ("argument","kind","byte_length","sha256")} for b in reply.get("buffers",[])]
        one_observation(ret["report"],reply["values"],buffers,reply["artifact"]["sha256"])
    need(buckets["PARAMETER_RUNNER_RETURN"][1][0]<buckets["INVOKE_INTENT"][0][0]
      and buckets["INVOKE_RETURN"][-1][0]<buckets["PARAMETER_RUNNER_ENTRY"][2][0],
      "NORM_OBSERVED_BETWEEN_STAGE_AND_ORIGINAL_RESTORE")

    for prefix,leases in (("",r["numeric_fact"]["original_complete_result"]["new_leases"]),
                          ("PARAMETER_",r["parameter_leases"])):
        for suffix in ("ACQUIRE_INTENT","ACQUIRE_RETURN","RELEASE_INTENT","RELEASE_RETURN"):
            need(len(buckets.get(prefix+suffix,[]))==2,"TWO_"+prefix+suffix)
        for i,label in enumerate(("page","merge") if not prefix else ("page","transition")):
            lease=leases[label]
            ai,ae=buckets[prefix+"ACQUIRE_INTENT"][i];ar,av=buckets[prefix+"ACQUIRE_RETURN"][i]
            ri,re=buckets[prefix+"RELEASE_INTENT"][i];rr,rv=buckets[prefix+"RELEASE_RETURN"][i]
            need(ai<ar<ri<rr and ae["slot"]==lease["slot"] and av["lease"]==lease
              and re["lease"]==lease and rv["lease"]==lease and rv["result"]["released"] is True,
              "MATCHED_FRESH_LEASE_LIFECYCLE")
            if prefix:need(ar<buckets["PARAMETER_RUNNER_ENTRY"][0][0]
              and buckets["PARAMETER_RUNNER_RETURN"][-1][0]<ri,"PARAMETER_CALLS_WITHIN_LEASES")
            else:need(ar<buckets["INVOKE_INTENT"][0][0]
              and buckets["INVOKE_RETURN"][-1][0]<ri,"NORM_CALLS_WITHIN_LEASES")
    pending=None;tools=[]
    for pos,event in enumerate(events):
        if event["event"]=="TOOL_INTENT":
            need(pending is None and event["tool"] in ("hia_describe","hia_read","hia_artifact"),
              "SERIAL_READ_CAPTURE_API_ONLY")
            pending=event
            if event["tool"]=="hia_artifact":
                need(event["arguments"]["source"]["kind"]=="path","SIX_NORMAL_FILE_CAPTURE_ROUTE")
        elif event["event"]=="TOOL_RETURN":
            need(pending is not None and event["tool"]==pending["tool"]
              and event["answer"]["status"]=="completed","EVERY_TOOL_INTENT_RETURNED")
            tools.append(event["tool"]);pending=None
    need(pending is None and tools.count("hia_artifact")==6,"EXACT_SIX_NORMAL_CAPTURES")
    need(not any("FAILED" in k or k in ("COMPILE_ENTRY","COMPILE_RETURN") for k in hist),
      "NO_NEW_COMPILE_OR_UNSETTLED_FAILURE_JOURNAL")
    COUNT["journal_events_checked"]=len(events);COUNT["matched_norm_invocations"]=582
    COUNT["matched_parameter_invocations"]=5;COUNT["matched_fresh_lease_lifecycles"]=4
    return {"all_event_counts":hist,"norm_invocations":582,"parameter_invocations":5,
      "fresh_lease_acquire_release_pairs":4,"formal_image_path_captures":6,
      "unreturned_recorded_target_invocations":0,"unreturned_recorded_API_intents":0,
      "norm_between_parameter_stage_and_inverse_restore":True,
      "journal_bytes":len(data),"journal_sha256":sha(data)}

def check_manifest(e,o):
    manifest=json.loads(e.descriptor(o["evidence_manifest"]))
    rows=manifest["files"]
    need(manifest["file_count"]==len(rows)==2546 and
      manifest["bytes"]==sum(x["bytes"] for x in rows)==35441420,"ORIGINAL_RUN_MANIFEST_COUNTS")
    names=set()
    for d in rows:
        due();rel=d["relative_path"];safe_name(rel)
        need(d["path"]==str(RUN/rel) and d["path"] not in names,"EXACT_RUN_MANIFEST_PATHS")
        names.add(d["path"]);bound=e.by_path.get(d["path"])
        need(bound is not None and all(bound[k]==d[k] for k in ("bytes","sha256")),"RUN_MANIFEST_CUSTODY_JOIN")
    actual={p for p in e.by_path if Path(p).is_relative_to(RUN)}
    need(actual==names|{str(RUN/"external/EXTERNAL_TERMINAL.private.json"),
      o["evidence_manifest"]["path"]},"FULL_RUN_NAMESPACE_NO_UNLISTED_MEMBER")
    need(len(actual)==2548,"FULL_RUN_ORIGINAL_COUNT")
    counts={"source":sum(Path(p).is_relative_to(SOURCE) for p in e.by_path),
      "metadata":sum(Path(p).is_relative_to(META) for p in e.by_path),"run":len(actual)}
    need(counts=={"source":71,"metadata":11,"run":2548},"SOURCE_METADATA_RUN_CUSTODY_COUNTS")
    need(len(e.by_path)-sum(counts.values())==11,"ELEVEN_INHERITED_ORIGINALS")
    COUNT["original_run_manifest_members_checked"]=len(rows)
    return {"source_originals":71,"metadata_originals":11,"run_originals":2548,
      "inherited_metadata_originals":11,"run_manifest_bound_files":2546,
      "source_freeze":58,"source_delivery_including_manifest":65,
      "postfreeze_root_metadata_separately_preserved":6,
      "whole_original_runtime_byte_closure_re_read_by_this_auditor":False,
      "runtime_scope":"Original successful worker postcheck plus retained descriptors; this audit reads saved ZIP only"}

def sync_output_tree():
    files=[];total=0
    for root,dirs,names in os.walk(OUT,followlinks=False):
        need(len(dirs)+len(names)<=64,"AUDIT_OUTPUT_ENTRY_CAP")
        for name in names:
            p=Path(root)/name;st=p.stat(follow_symlinks=False);stable(st)
            need(st.st_size<=16*1024**2,"AUDIT_OUTPUT_MEMBER_CAP")
            total+=st.st_size;files.append(p)
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    need(len(files)<=32 and total<=32*1024**2,"AUDIT_OUTPUT_TOTAL_CAP")
    fd=os.open(OUT.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"files":len(files),"bytes":total}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("AUDIT_DEADLINE")))
    signal.signal(signal.SIGXCPU,lambda *_:(_ for _ in ()).throw(TimeoutError("AUDIT_CPU")))
    signal.setitimer(signal.ITIMER_REAL,max(0.001,DEADLINE-time.monotonic()))
    payload=sys.stdin.buffer.read(1024*1024+1)
    need(len(payload)<=1024*1024,"BOUNDED_ROOT_STDIN")
    envelope=json.loads(payload);need(set(envelope)=={"config","script_utf8"},"ROOT_ENVELOPE_FIELDS")
    config=envelope["config"];script=envelope["script_utf8"].encode("utf-8")
    need(config["schema"]=="hepta.owner587.saved-audit.root-config.v1"
      and config["script_bytes"]==len(script) and config["script_sha256"]==sha(script)
      and sys.orig_argv[-1]==envelope["script_utf8"],"EXACT_EXECUTED_FROZEN_SOURCE")
    need(config["saved_audit_only_admitted"] is True and config["new_science_allowed"] is False
      and config["output_root"]==str(OUT) and config["archive"]==
        {"path":str(ARCHIVE),"bytes":ZIP_BYTES,"sha256":ZIP_SHA},"ROOT_FIXED_SAVED_ONLY_SCOPE")
    need(sys.version==config["expected_python"] and sys.executable==config["expected_executable"],
      "ACTUAL_FROZEN_ORIGINAL_INTERPRETER")
    need(sys.flags.isolated==1 and sys.flags.no_site==1 and sys.dont_write_bytecode and sys.flags.optimize==0
      and sys.version_info[:2]==(3,12) and sys.platform=="linux" and sys.byteorder=="little",
      "STDLIB_AUDIT_RUNTIME_AND_FLAGS")
    need(OUT.parent.is_dir() and OUT.parent.resolve()==OUT.parent and not OUT.exists(),"ONE_NEW_AUDIT_ROOT")
    OUT.mkdir(mode=0o700);sys.addaudithook(guard)
    e=None
    try:
        create("AUDIT_SOURCE.py",script);create("ROOT_CONFIG.private.json",wire(config))
        e=Evidence();r,o,cfg,meta=source_and_terminals(e)
        states,cache,sql=check_sql(e,r,cfg)
        norm,capture=check_norm(e,r,states,cache)
        parameter=check_parameter(e,r,states,cache,capture)
        journal=check_journal(e,r,norm);custody=check_manifest(e,o)
        e.close();e=None;due()
        report={"schema":"hepta.target-word.original-owner587.actual-independent-review.v1",
          "review_pass":True,"status":"completed_saved_only_independent_audit",
          "bindings":{"original_archive":{"bytes":ZIP_BYTES,"sha256":ZIP_SHA},
            "original_result":{"bytes":23816,"sha256":RESULT_SHA},
            "original_outer":{"bytes":1844,"sha256":OUTER_SHA},
            "root_tool_observations":{"bytes":18305,"sha256":ROOT_OBS_SHA},
            "source_freeze_sha256":FREEZE_SHA,"custody_index_sha256":INDEX_SHA,
            "audit_source":{"bytes":len(script),"sha256":sha(script)}},
          "original_physical_calls":{"parameter":5,"norm":582,"total":587},
          "original_authoritative_provider_terminal_checked":True,
          "original_owner_child_reaped_and_deadline_checked":True,
          "source_manifest_and_closed_store_custody":custody,
          "saved_SQL_checks":sql,"independent_complete_integer_norm":norm,
          "parameter_restore_checks":parameter,"physical_journal_checks":journal,
          "saved_cgroup_observation":{"cpu_max":["100000","100000"],"memory_max":"1073741824","nice":15,
            "continuous_observation_claimed":False},
          "new_auditor_work":dict(COUNT),
          "new_target_calls":{"SDK":0,"compiler":0,"VM":0,"native":0,"model":0,"forward":0,"RNG":0,"training":0},
          "proof_scope":{"complete_saved_native_output_bytes_independently_read":True,
            "six_complete_effective_images_independently_reduced":True,
            "arbitrary_image_native_refinement":False,"reexecuted_original_float_norm":False,
            "live_model_pointer_patch":False,"production_adoption":False,
            "quality_or_financial_reward_improvement":False,"prior_failed_runs_reclassified":False},
          "auditor_wall_prefix_seconds":time.monotonic()-START,
          "auditor_CPU_prefix_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime+
             resource.getrusage(resource.RUSAGE_SELF).ru_stime,
          "auditor_external_terminal_not_yet_observed":True}
        # Explicit public fields above never contain issued artifact references,
        # lease IDs, runtime capabilities, private SQL rows, or raw tool replies.
        review=create("ACTUAL_INDEPENDENT_REVIEW.public.json",wire(report))
        create("CHECKED_ORIGINAL_IDENTITIES.private.json",wire({
          "originals": [{"path":str(ARCHIVE),"bytes":ZIP_BYTES,"sha256":ZIP_SHA}],
          "original_result":str(RUN/"phase/RESULT.private.json"),
          "audit_external_terminal_required":True}))
        due();limits=sync_output_tree()
        terminal={"schema":"hepta.owner587.saved-audit.terminal.v1","status":"completed",
          "success_exit_planned":0,"review":review,"original_archive_unchanged":True,
          "counts_finalized":True,"work":dict(COUNT),"output_before_terminal":limits,
          "elapsed_before_terminal_fsync_seconds":time.monotonic()-START,
          "new_target_native_calls":0,"new_VM_or_model_calls":0}
        create("TERMINAL.public.json",wire(terminal));sync_output_tree();due()
        print(json.dumps({"status":"completed_saved_audit","review":review,"counts":dict(COUNT)},sort_keys=True),flush=True)
        return 0
    except BaseException as exc:
        if e is not None:
            try:e.close()
            except BaseException:pass
        failure={"schema":"hepta.owner587.saved-audit.failure.v1","status":"failed",
          "exception_type":type(exc).__name__,"message":str(exc),
          "completed_prefix_counters_only":dict(COUNT),
          "scientific_rerun_or_store_mutation_performed":False,
          "original_science_not_reclassified":"AUDITOR_FAILURE_DOES_NOT_CHANGE_ORIGINAL_RUN"}
        try:create("FAILURE.private.json",wire(failure));sync_output_tree()
        except BaseException:pass
        print(json.dumps({"status":"failed","exception_type":type(exc).__name__,"message":str(exc)}),flush=True)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
