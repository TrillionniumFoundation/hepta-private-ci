"""Saved-artifact integrity audit only; no actor/reference/metric/sample execution."""
import time, signal, resource
ENTRY=time.monotonic()
def expired(*_): raise TimeoutError("SAVED_AUDIT_DEADLINE")
signal.signal(signal.SIGALRM,expired)
signal.signal(signal.SIGTERM,expired)
signal.setitimer(signal.ITIMER_REAL,45)
resource.setrlimit(resource.RLIMIT_CPU,(30,32))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
import ast,hashlib,json,math,os,stat,struct,sys,traceback,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-continuous-prior-quality-bd7197-v1/run_once")
SRC=ROOT.parent/"source"
SCI=ROOT/"actual_once/science"
OUT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-continuous-prior-saved-audit-bd7197-v3")
ARCHIVE=ROOT/"CONTINUOUS_PRIOR_QUALITY_V1.zip"
PIN={"bytes":99459657,"sha256":"1d901aa15070ecbe943cb27402f6bccc77e9cd9c6a5e47b23172e29d5121b593"}
FREEZE="42dc9b68609a7f0139639394d2a1fdaf69342fe6876b137e33b6344c790697ce"
REVIEW="585cfdc678ec676e9e625cb3c87ef16e59871028e33fbd85a2169b09756cf6fd"
RESULT="c5e1a085ba670d17f1ee243f128d7898973d94c429b985647a9531704189add0"
checks=[]
def need(v,name):
    if not v: raise ValueError(name)
    checks.append(name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def stable(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink)
def opened(path):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path,"ABSOLUTE_NO_LINK:"+str(path))
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);st=os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
        os.close(fd);raise ValueError("REGULAR_SINGLE_LINK:"+str(path))
    return fd,st
def stream_hash(stream):
    h=hashlib.sha256();size=0
    while True:
        block=stream.read(1048576)
        if not block:break
        h.update(block);size+=len(block)
    return {"bytes":size,"sha256":h.hexdigest()}
def descriptor(path):
    fd,before=opened(path)
    with os.fdopen(fd,"rb") as f:
        d=stream_hash(f);after=os.fstat(f.fileno())
    need(stable(before)==stable(after)==stable(Path(path).stat()),"FILE_STABLE:"+str(path))
    return d
def read_json(path,limit=2097152):
    fd,before=opened(path)
    with os.fdopen(fd,"rb") as f:
        raw=f.read(limit+1);after=os.fstat(f.fileno())
    need(len(raw)<=limit and stable(before)==stable(after)==stable(Path(path).stat()),"JSON_STABLE:"+str(path))
    return json.loads(raw),{"bytes":len(raw),"sha256":sha(raw)}
def save_bytes(path,raw):
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"bytes":len(raw),"sha256":sha(raw)}
def save(path,obj):return save_bytes(path,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def safe_name(name):
    p=PurePosixPath(name)
    need(isinstance(name,str) and name and not p.is_absolute() and p.as_posix()==name and all(x not in ("",".","..") for x in p.parts),"SAFE_MEMBER:"+str(name))
    return name
OUT.mkdir(mode=0o700)
source_desc=save_bytes(OUT/"AUDIT_SOURCE.py",AUDIT_SOURCE_BYTES)
save(OUT/"AUDIT_INTENT.json",{"schema":"hepta.continuous-prior.saved-artifact-audit-intent.v1","source":source_desc,"archive":PIN,"scope":"stdlib bytes/hash/CRC/header/identity/counter audit only","wall_seconds":45,"cpu_soft_hard":[30,32],"address_space_bytes":268435456,"automatic_retries":0})
try:
    freeze,freeze_d=read_json(ROOT/"SOURCE_FREEZE.json")
    review,review_d=read_json(ROOT/"INDEPENDENT_SOURCE_REVIEW.json")
    protocol,protocol_d=read_json(SRC/"PROTOCOL.json")
    manifest,manifest_d=read_json(ROOT/"actual_once/ARTIFACT_MANIFEST.json")
    sm,sm_d=read_json(SCI/"MANIFEST.json")
    owner,owner_d=read_json(ROOT/"OWNER_TERMINAL.json")
    actual,actual_d=read_json(ROOT/"actual_once/ACTUAL_EXECUTION.json")
    worker,worker_d=read_json(SCI/"WORKER_TERMINAL.json")
    result,result_d=read_json(SCI/"RESULT.json")
    checker,checker_d=read_json(SCI/"SAVED_CHECK.json")
    need(freeze_d["sha256"]==FREEZE and review_d["sha256"]==REVIEW and result_d["sha256"]==RESULT,"PINNED_SOURCE_REVIEW_RESULT")
    need(owner["actual_execution"]==actual and owner["status"]=="COMPLETED" and owner["process_exit_code"]==0,"OWNER_ACTUAL_MATCH")
    need(actual["status"]=="COMPLETED" and actual["returncode"]==0 and actual["error"] is None and actual["timed_out"] is False,"ACTUAL_SUCCESS")
    c=actual["cleanup"]
    need(c["child_reaped"] is True and c["cleanup_confirmed"] is True and c["host_emergency_cleanup_required"] is False and c["returncode"]==0 and c["timeout"] is False and c["cleanup_problems"]==[],"ACTUAL_REAP_CLEANUP")
    need(actual["source_freeze_sha256"]==FREEZE and actual["independent_source_review_sha256"]==REVIEW,"ACTUAL_SOURCE_IDENTITIES")
    need(actual["inputs_before"]==actual["inputs_after"]=={"bytes":116382126,"files":2019,"hash_match":True},"SOURCE_BEFORE_AFTER_REPORTED")
    need(worker["status"]=="completed" and worker["source_unchanged"] is True and worker["result_sha256"]==RESULT and worker["manifest_sha256"]==sm_d["sha256"],"WORKER_SUCCESS_IDENTITIES")
    need(result["status"]=="COMPLETED_DIAGNOSTIC_ONLY" and result["accepted_diagnostic"] is True and checker["accepted"] is True,"SAVED_DIAGNOSTIC_ACCEPTED")
    sources=freeze["sources"]
    need(len(sources)==30 and freeze["protocol_sha256"]==protocol_d["sha256"],"THIRTY_SOURCES")
    expected={}
    local={}
    def add(name,path,d):
        safe_name(name)
        need(name not in expected and set(d)=={"bytes","sha256"},"UNIQUE_EXPECTED:"+name)
        expected[name]=d;local[name]=path
    need(len(manifest["files"])==91 and len(sm)==85,"MANIFEST_COUNTS")
    for d in manifest["files"]:
        add("actual_once/"+safe_name(d["path"]),ROOT/"actual_once"/d["path"],{"bytes":d["bytes"],"sha256":d["sha256"]})
    add("actual_once/ARTIFACT_MANIFEST.json",ROOT/"actual_once/ARTIFACT_MANIFEST.json",manifest_d)
    for name,d in sources.items():add("source/"+safe_name(name),SRC/name,d)
    for name,d in [("SOURCE_FREEZE.json",freeze_d),("INDEPENDENT_SOURCE_REVIEW.json",review_d)]:
        add(name,ROOT/name,d)
    intent,intent_d=read_json(ROOT/"SCIENCE_INTENT.json")
    add("SCIENCE_INTENT.json",ROOT/"SCIENCE_INTENT.json",intent_d)
    need(len(expected)==125,"EXPECTED_125_MEMBERS")
    actual_files={p.relative_to(ROOT/"actual_once").as_posix() for p in (ROOT/"actual_once").rglob("*") if p.is_file()}
    need(actual_files=={d["path"] for d in manifest["files"]}|{"ARTIFACT_MANIFEST.json"},"ACTUAL_NAMESPACE_CLOSED")
    source_files={p.relative_to(SRC).as_posix() for p in SRC.rglob("*") if p.is_file()}
    need(source_files==set(sources),"SOURCE_NAMESPACE_CLOSED")
    for name,d in sm.items():
        need(expected["actual_once/science/"+safe_name(name)]==d,"INNER_OUTER_MANIFEST:"+name)
    need(set(p.name for p in SCI.iterdir() if p.is_file())==set(sm)|{"MANIFEST.json","WORKER_TERMINAL.json"},"SCIENCE_NAMESPACE_CLOSED")
    need(descriptor(ARCHIVE)==PIN and {k:owner["archive"][k] for k in ("bytes","sha256")}==PIN,"ARCHIVE_ORIGINAL_BYTES")
    members=[]
    archive_before=ARCHIVE.stat()
    with zipfile.ZipFile(ARCHIVE,"r") as z:
        names=z.namelist()
        need(len(names)==len(set(names))==125 and set(names)==set(expected),"ZIP_EXACT_NAMESPACE")
        for zi in z.infolist():
            name=safe_name(zi.filename)
            need(not zi.is_dir() and not (zi.flag_bits&1) and zi.compress_type==zipfile.ZIP_STORED and not stat.S_ISLNK(zi.external_attr>>16),"ZIP_SAFE_STORED:"+name)
            need(zi.file_size==expected[name]["bytes"],"ZIP_SIZE:"+name)
            with z.open(zi) as f:d=stream_hash(f)
            need(d==expected[name],"ZIP_STREAM_CRC_SHA:"+name)
            need(descriptor(local[name])==d,"LOCAL_MEMBER_IDENTITY:"+name)
            members.append({"member":name,"bytes":d["bytes"],"sha256":d["sha256"],"crc32":"%08x"%zi.CRC})
    need(stable(archive_before)==stable(ARCHIVE.stat()),"ARCHIVE_STABLE_THROUGH_AUDIT")
    counts=result["actual_call_counts"]
    fixed=protocol["exact_call_counts"]
    variable={"generator_getrandbits_calls","generator_getrandbits_bits_requested"}
    need(len(fixed)==31 and counts==worker["actual_call_counts"] and counts["entered"]==counts["completed"],"31_FIXED_33_API_COUNTERS")
    need(set(counts["entered"])==set(fixed)|variable,"EXACT_COUNTER_KEY_SET")
    for phase in ("entered","completed"):
        for name,value in fixed.items():need(counts[phase][name]==value,"FIXED_COUNT:"+phase+":"+name)
    need(counts["completed"]["generator_getrandbits_calls"]==7346 and counts["completed"]["generator_getrandbits_bits_requested"]==24005,"VARIABLE_RNG_REPORTED")
    need(result["continuous_evaluated_branches_completed"]==14374952<=result["dense_branch_upper_bound"]==22364288,"BRANCH_REPORTED_BOUND")
    need(checker["flows"]==64 and checker["independent_seed_pairs"]==32 and checker["supplied_observations"]==4096 and checker["continuous_saved_states"]==4160 and checker["continuous_joint_raw_bytes"]==93717504,"CHECKER_COVERAGE_REPORTED")
    need(checker["RNG_replays"]==0 and checker["continuous_actor_imports"]==0 and checker["continuous_filter_reexecutions"]==0 and checker["continuous_exact_64_step_reference_claimed"] is False and checker["continuous_Beta_tables_or_parameter_covariances_independently_recomputed"] is False,"CONTINUOUS_CHECKER_SCOPE_LIMIT")
    need(result["native_calls"]==result["new_fits"]==result["old_panel_reads"]==0 and result["production_adoption"] is False and result["NDU_or_market_gain_claimed"] is False,"NO_TARGET_ADOPTION_OR_EXTRA_FITS")
    rollback,rollback_d=read_json(SCI/"PRIOR_EDIT_ROLLBACK.json")
    prior=checker["prior_edit_check"]
    need(prior["accepted"] is True and prior["changed_word_count"]==prior["stored_prior_words"]==24 and prior["other_tensors_unchanged"] is True and prior["exact_parent_file_restore"] is True,"PRIOR_EDIT_SAVED_CHECK")
    need(all(rollback[k] is True for k in ("stage_loaded","staged","restore_loaded","restored")),"RESEARCH_FILE_RESTORE_REPORTED")
    need(descriptor(SCI/"PRIOR_EDIT_TRANSACTION_RESTORED.npz")==sources["weights/zero_reset_control.npz"],"RESEARCH_FILE_RESTORE_ORIGINAL_BYTES")
    need(descriptor(SCI/"PRIOR_EDIT.npz")["sha256"]==prior["derived_research_npz_sha256"]==rollback["edited_sha256"],"PRIOR_EDIT_FILE_IDENTITY")
    with zipfile.ZipFile(SRC/"weights/zero_reset_control.npz") as pz,zipfile.ZipFile(SCI/"PRIOR_EDIT.npz") as ez:
        pn=pz.namelist();en=ez.namelist()
        need(len(pn)==len(set(pn))==len(en)==len(set(en)) and set(pn)==set(en),"NPZ_IDENTICAL_MEMBER_NAMES")
        changed=[name for name in pn if pz.read(name)!=ez.read(name)]
        need(set(changed)=={"prior.npy","metadata.npy"},"NPZ_ONLY_PRIOR_AND_LINEAGE_CHANGED")
        metadata_raw=ez.read("metadata.npy")
        need(metadata_raw[:6]==b"\x93NUMPY" and metadata_raw[6:8]==b"\x01\x00","METADATA_NPY_HEADER")
        header_size=int.from_bytes(metadata_raw[8:10],"little")
        mh=ast.literal_eval(metadata_raw[10:10+header_size].decode("latin1"))
        payload=metadata_raw[10+header_size:]
        need(mh["descr"]=="|u1" and mh["fortran_order"] is False and mh["shape"]==(len(payload),),"METADATA_BYTE_VECTOR")
        meta=json.loads(payload)
        cert,cert_d=read_json(SCI/"PRIOR_EDIT_CERTIFICATE.json")
        need(meta=={"schema":"hepta.regime-belief-weights.v1","identity":cert["edited_model_id"],"parent":cert["parent_model_id"]},"DERIVED_LINEAGE_CERTIFICATE_IDENTITY")
    index,index_d=read_json(SCI/"CONTINUOUS_STATE_INDEX.json")
    need(index["raw_bytes"]==93717504 and len(index["states"])==4160,"STATE_INDEX_COVERAGE")
    cursor=0;state_hashes=0
    fd,before=opened(SCI/"continuous_joint.f64le")
    with os.fdopen(fd,"rb") as f:
        for k,d in enumerate(index["states"]):
            row,t=divmod(k,65);size=8*(2 if t==0 else 2*t*(t+1))
            need(d["row"]==row and d["cursor"]==t and d["offset"]==cursor and d["bytes"]==size,"STATE_INDEX_ORDER")
            raw=f.read(size)
            need(len(raw)==size and sha(raw)==d["sha256"],"STATE_SAVED_BYTES_SHA")
            cursor+=size;state_hashes+=1
        need(f.read(1)==b"" and cursor==93717504,"STATE_EXACT_EOF")
        after=os.fstat(f.fileno())
    need(stable(before)==stable(after)==stable((SCI/"continuous_joint.f64le").stat()),"JOINT_INDEX_READ_STABLE")
    header_checks=[]
    for name,shape in protocol["storage"]["array_shapes"].items():
        path=SCI/(name+".npy")
        fd,before=opened(path)
        with os.fdopen(fd,"rb") as f:
            need(f.read(6)==b"\x93NUMPY","NPY_MAGIC:"+name)
            version=f.read(2);need(version in (b"\x01\x00",b"\x02\x00"),"NPY_VERSION:"+name)
            width=2 if version==b"\x01\x00" else 4
            hlen=int.from_bytes(f.read(width),"little")
            need(0<hlen<=4096,"NPY_HEADER_BOUND:"+name)
            h=ast.literal_eval(f.read(hlen).decode("latin1"))
            need(h["descr"]=="<f8" and h["fortran_order"] is False and tuple(h["shape"])==tuple(shape),"NPY_HEADER_IDENTITY:"+name)
            payload=8*math.prod(shape);offset=f.tell()
            need(offset+payload==before.st_size,"NPY_PAYLOAD_EXTENT:"+name)
            after=os.fstat(f.fileno())
        need(stable(before)==stable(after)==stable(path.stat()),"NPY_HEADER_STABLE:"+name)
        header_checks.append({"name":name,"shape":shape,"payload_bytes":payload,"header_bytes":offset})
    need(sum(x["payload_bytes"] for x in header_checks)==3150336,"OTHER_ARRAY_PAYLOAD_BYTES")
    for ri in range(64):
        r,rd=read_json(SCI/("record_%03d.json"%ri),32768)
        g=ri//32;pair=(ri%32)//2;mirror=1 if ri%2==0 else -1
        need((r["family"],r["pair"],r["mirror"],r["seed"])==(protocol["design"]["families"][g]["name"],pair,mirror,202701010900000+g*10000+pair),"RECORD_FROZEN_IDENTITY")
        need(set(r["metrics"])==set(protocol["methods"]),"RECORD_SIX_ACTORS")
    progress_path=SCI/"VERIFIER_PROGRESS.jsonl"
    fd,before=opened(progress_path)
    with os.fdopen(fd,"rb") as f:
        rows=[json.loads(line) for line in f];after=os.fstat(f.fileno())
    need(stable(before)==stable(after)==stable(progress_path.stat()) and len(rows)==64,"VERIFIER_64_DURABLE_SNAPSHOTS")
    prev={phase:{key:0 for key in counts[phase]} for phase in ("entered","completed")}
    for i,row in enumerate(rows):
        need(row["completed_rows"]==i+1,"VERIFIER_PROGRESS_ORDER")
        current=row["counts"]
        for phase in ("entered","completed"):
            expected_keys=set(counts[phase])-({"saved_verifier"} if phase=="completed" else set())
            need(set(current[phase])==expected_keys,"PROGRESS_COUNTER_KEYS_EXACT_PRE_RETURN")
            for key,val in current[phase].items():
                need(type(val) is int and prev[phase][key]<=val<=counts[phase][key],"PROGRESS_COUNTER_MONOTONE")
        prev=current
    final_progress=json.loads(json.dumps(prev))
    need("saved_verifier" not in final_progress["completed"],"LAST_PROGRESS_PRE_VERIFIER_RETURN")
    final_progress["completed"]["saved_verifier"]=1
    need(final_progress==counts,"LAST_PROGRESS_TO_RETURN_COUNTS")
    posthoc={}
    for name,expected_d in [
        ("ROOT_EXECUTION_TOOL_OBSERVATIONS.private.json",{"bytes":11514,"sha256":"8b367e8605c92f2cb6be34e88ffecc01fc743734596fd5072130002ffa57a7bb"}),
        ("ROOT_PREPARATION_TOOL_OBSERVATIONS.private.json",{"bytes":514817,"sha256":"d30a22da07e0f331d95489b077bd7e2c9516e078f4ef9de51432fe5168780241"})]:
        observed=descriptor(ROOT/name)
        need(observed==expected_d,"POSTHOC_PRIVATE_OBSERVATION_IDENTITY:"+name)
        posthoc[name]={"descriptor":observed,"inside_original_scientific_archive":False,"content_published":False,"semantic_scope":"Serialized original tool objects, not network wire bytes"}
    inventory_d=save(OUT/"ARCHIVE_MEMBER_AUDIT.json",{"schema":"hepta.continuous-prior.archive-member-audit.v1","archive":PIN,"members":members,"complete_namespace_verified":True,"every_member_streamed_to_EOF_with_CRC_and_SHA":True,"every_member_matches_current_original_file":True})
    audit={
      "schema":"hepta.continuous-prior.saved-artifact-audit.v1",
      "status":"PASSED","audit_pass":True,
      "bindings":{"source":source_desc,"source_freeze":freeze_d,"source_review":review_d,"archive":PIN,"artifact_manifest":manifest_d,"science_manifest":sm_d,"original_result":result_d,"owner_terminal":owner_d,"actual_execution":actual_d,"worker_terminal":worker_d,"saved_check":checker_d,"state_index":index_d,"member_audit":inventory_d},
      "posthoc_private_tool_observations":posthoc,
      "saved_archive":{"members":len(members),"all_CRC_SHA_local_bytes_match":True,"source_members":30,"science_manifest_entries":85,"actual_artifact_manifest_entries":91,"full_joint_bytes":93717504,"state_byte_hashes_verified":state_hashes,"state_values_decoded_or_recomputed":0,"npy_headers_verified":header_checks,"records_identities_verified":64,"verifier_progress_snapshots_verified":64},
      "actual_call_counts":counts,"fixed_API_counter_keys":31,"variable_API_counter_keys":2,"continuous_branches_reported":result["continuous_evaluated_branches_completed"],
      "saved_checker":{"accepted":checker["accepted"],"maximum_absolute_errors":checker["maximum_absolute_errors"],"prior_edit_check_summary":{"accepted":prior["accepted"],"changed_words_reported":prior["changed_word_count"],"other_tensors_unchanged":prior["other_tensors_unchanged"],"restored_file_original_bytes_verified":True,"only_prior_array_and_required_lineage_metadata_differ_verified":True},"original_report_scope":checker["scope"]},
      "reported_input_rehash":{"before":actual["inputs_before"],"after":actual["inputs_after"],"independently_rehashed_runtime_files_in_this_audit":0,"independently_rehashed_source_files_in_this_audit":30},
      "no_new_numerical_execution":{"actor_calls":0,"model_forwards":0,"DP_steps":0,"reference_steps":0,"metrics_calls":0,"generator_calls":0,"native_calls":0,"numpy_imports":0,"torch_imports":0},
      "not_claimed":["full64 continuous analytic error bound","population generalization","financial NDU or profit improvement","production adoption","original source-draft blockers were runtime blockers after explicit admission","private posthoc tool observations were inside original ZIP"],
      "passed_assertions":len(checks),"elapsed_before_report_fsync_seconds":time.monotonic()-ENTRY}
    report_d=save(OUT/"AUDIT_RESULT.json",audit)
    need(time.monotonic()-ENTRY<45,"AUDIT_TOTAL_DEADLINE")
    terminal={"schema":"hepta.continuous-prior.saved-audit-terminal.v1","status":"COMPLETED","exit_code":0,"result":report_d,"member_inventory":inventory_d,"wall_before_terminal_fsync_seconds":time.monotonic()-ENTRY,"additional_scientific_execution":0}
    terminal_d=save(OUT/"AUDIT_TERMINAL.json",terminal)
    print(json.dumps({"status":"COMPLETED","result":report_d,"terminal":terminal_d,"member_inventory":inventory_d,"elapsed_including_terminal_fsync_seconds":time.monotonic()-ENTRY,"additional_scientific_execution":0},sort_keys=True),flush=True)
except BaseException as e:
    failure={"schema":"hepta.continuous-prior.saved-audit-failure.v1","status":"FAILED","error_type":type(e).__name__,"error":str(e),"completed_assertions":len(checks),"elapsed":time.monotonic()-ENTRY,"additional_scientific_execution":0}
    try:save(OUT/"AUDIT_FAILURE.json",failure)
    except BaseException:pass
    print(json.dumps(failure,sort_keys=True),flush=True)
    raise
