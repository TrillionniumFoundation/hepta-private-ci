"""Seal cancelled B2 V3 bytes. No candidate import, ELF load, model or E evaluation."""
import collections, gzip, hashlib, io, json, os, pathlib, re, stat, sys, tarfile
BASE=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-b2-v3-cancelled-delivery-20261223-v1")
SOURCE=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v3")
STUDY=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-study-20261223-v3")
MAX_TOTAL=128*1048576
MAX_FILE=96*1048576
MAX_ARCHIVE=64*1048576
def need(ok,msg):
    if not ok: raise ValueError(msg)
def enc(v): return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def put(p,b):
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def sha(b): return hashlib.sha256(b).hexdigest()
def st(s): return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def regular(p):
    need(p.is_absolute() and all(not q.is_symlink() for q in (p,*p.parents)),"no source symlink")
    s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=MAX_FILE,"regular bounded source")
    return s
def read(p):
    a=regular(p)
    with p.open("rb") as f:b=f.read(MAX_FILE+1)
    need(st(a)==st(regular(p)) and len(b)==a.st_size,"stable source read")
    return b
def identity(p):
    a=regular(p);h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    need(st(a)==st(regular(p)),"stable identity")
    return {"path":str(p),"bytes":a.st_size,"sha256":h.hexdigest()},st(a)
def frontier(root):
    out=[]
    for base,dirs,files in os.walk(root,followlinks=False):
        for n in dirs:
            p=pathlib.Path(base)/n;s=p.lstat();need(stat.S_ISDIR(s.st_mode) and not p.is_symlink(),"unlinked directory")
        for n in files:
            p=pathlib.Path(base)/n;regular(p);out.append(p.relative_to(root).as_posix())
    return sorted(out)
def main():
    need(__debug__ and len(sys.argv)==1,"exact collector entry")
    iraw=read(BASE/"INVENTORY_V1.json")
    need(sha(iraw)=="63728fda35505b7dd6ac0530852c7141a0dc3ac681c4a1205c4869ea9663de14","frozen cancellation inventory")
    inv=json.loads(iraw);out=BASE/"complete-v1";out.mkdir()
    put(out/"BEGIN.json",enc({"scope":"read-only cancellation collection","scientific_executions":0,"candidate_imports":0}))
    rows=[];known={};roots={}
    for label,items in inv["roots"].items():
        root=pathlib.Path(items[0]["path"]).parents[len(pathlib.PurePosixPath(items[0]["relative"]).parts)-1]
        roots[label]=root
        need(frontier(root)==[r["relative"] for r in items],"same complete "+label+" frontier")
        for r in items:
            need(st(regular(pathlib.Path(r["path"])))==r["stat"],"inventory original unchanged")
            rows.append({"member":label+"/"+r["relative"],"original_path":r["path"]})
    for r in inv["source_after_cancellation"]:
        p=pathlib.Path(r["path"]);need(st(regular(p))==r["stat"],"same frozen source stat")
        rows.append({"member":"source88/"+p.relative_to(SOURCE).as_posix(),"original_path":str(p),"expected":r})
    rows.append({"member":"source88/SOURCE_MANIFEST_B2_V3.json","original_path":str(SOURCE/"SOURCE_MANIFEST_B2_V3.json"),"expected":inv["source_manifest"]})
    for n in ("INVENTORY_V1.py","INVENTORY_V1.json","INVENTORY_SUMMARY_V1.json",
              "METADATA_PATHS_V1.py","METADATA_PATHS_V1.json","AUTHORITATIVE_CANCELLED_STATUS_TOOL_V1.json",
              "COLLECT_CANCELLED_V1.py","COLLECT_CANCELLED_V2.py","COLLECTION_PLAN_V1.json"):
        rows.append({"member":"collection/"+n,"original_path":str(BASE/n)})
    total=0
    for r in rows:
        p=pathlib.Path(r["original_path"]);pin,s=identity(p)
        if "expected" in r:
            e=r.pop("expected");need(pin["bytes"]==e["bytes"] and pin["sha256"]==e["sha256"],"declared original source pin")
        r["original"]=pin;r["stat_before"]=s;total+=pin["bytes"]
        need(r["member"] not in known,"unique archive member");known[r["member"]]=r
    need(len(rows)<=5000 and total<=MAX_TOTAL,"bounded original archive")
    study={r["relative"]:r for r in inv["roots"]["study"]}
    def obj(rel):
        need(rel in study,"retained metadata member")
        return json.loads(read(STUDY/rel))
    groups=collections.defaultdict(list)
    for rel in study:groups[pathlib.PurePosixPath(rel).name].append(rel)
    starts=sorted(r for r in study if re.fullmatch(r"CALL_[0-9]{3}_BEGIN.json",pathlib.PurePosixPath(r).name))
    returns=sorted(r for r in study if re.fullmatch(r"CALL_[0-9]{3}_RESULT.json",pathlib.PurePosixPath(r).name))
    returned=[];unfinished=[]
    for rel in returns:
        d=obj(rel);need(d["status"]=="COMPLETE","complete retained Reader result")
        begin=rel.replace("_RESULT.json","_BEGIN.json");need(begin in study,"result has original begin")
        returned.append({"path":str(STUDY/rel),"status":d["status"],
          "terminal_monotonic_ns":d["actual_terminal_clock"]["monotonic_ns"]})
    for rel in starts:
        if rel.replace("_BEGIN.json","_RESULT.json") not in study:unfinished.append(str(STUDY/rel))
    costs=[]
    for rel in groups["COST_PROJECTION.json"]:
        d=obj(rel);c=d["cost_record"]
        need(c["status"]=="COMPLETE" and c["stage"]=="validation_parent","original complete bootstrap phase")
        costs.append({"path":str(STUDY/rel),"cost_record":c})
    envelopes=[]
    for rel in groups["END.json"]:
        d=obj(rel);need(d["schema"]=="hepta.learn.har.a4-unit-envelope-end.v3","original unit envelope")
        a,b=d["original_before"],d["after_science_and_retention"]
        need(a["clock_id"]==b["clock_id"] and a["owner_binding"]==b["owner_binding"],"same measured owner")
        envelopes.append({"path":str(STUDY/rel),"unit":d["unit"],"status":d["status"],
          "monotonic_wall_ns":b["clock"]["monotonic_ns"]-a["clock"]["monotonic_ns"],
          "cgroup_cpu_ns":b["cpu_usage_ns"]-a["cpu_usage_ns"],
          "original_before":a,"after_science_and_retention":b})
    phase_rows=[{"path":str(STUDY/rel),"value":obj(rel)} for rel in groups["PHASE_BEGIN.json"]]
    origin=obj("B1_ORIGINAL_START.json")["original_before"]
    latest=max((r["value"]["actual_before"] for r in phase_rows),key=lambda x:x["clock"]["monotonic_ns"])
    need(latest["clock_id"]==origin["clock_id"] and latest["cgroup"]==origin["cgroup"],"same actual prefix clock/cgroup")
    terminal_names=["E_RELEASE.json","E_RELEASE_EVENT.json","CONTROLLER_TERMINAL.json",
      "SCIENTIFIC_RESULT.json","CHAIN_EVENTS.json","GROSS_AND_SHARED_COST.json","COST_RECORDS.json"]
    terminal_presence={n:n in study for n in terminal_names}
    runtime_exit=json.loads(read(roots["runtime"]/"exit.json"))
    runtime_start=json.loads(read(roots["runtime"]/"started.json"))
    need(runtime_exit["job_id"]=="1a2a696bd16-d253-18a5b" and runtime_exit["cancelled"] is True
         and runtime_exit["exit_code"]==-15 and runtime_exit["timed_out"] is False,"same original cancellation")
    obs={"schema":"hepta.research.cancelled-har-study-observation.v1",
      "status":"CANCELLED_NOT_SCIENTIFIC_COMPLETE","original_job":runtime_exit["job_id"],
      "actual_exit":runtime_exit,"original_monotonic_origin":origin,
      "confirmed_complete_reader_result_records":len(returned),"reader_begin_records":len(starts),
      "unmatched_reader_begins":unfinished,"reader_completion_exact":None,
      "source_conditional_reader_entry_lower":len(returned),"source_conditional_reader_entry_upper":len(starts),
      "reader_entry_range_scope":"Same frozen source emits one begin before each single Reader call. An unmatched begin does not prove entry or completion; no auto-retry. This is not a claim of a final A2 result.",
      "confirmed_native_return_records":0,
      "native_reserved_in_all_observed_phases":sum(r["value"]["native_reserved"] for r in phase_rows),
      "native_scope":"Only observed validation_parent bootstrap phases; no native phase or F0 record exists.",
      "bootstrap_processes_started":len(phase_rows),"bootstrap_invocation_results":len(groups["RESULT.json"]),
      "complete_bootstrap_envelopes":len(envelopes),"complete_original_cost_projections":costs,
      "completed_bootstrap_envelopes":envelopes,"all_observed_phase_begins":phase_rows,
      "last_retained_global_cgroup_observation":latest,
      "known_prefix_monotonic_elapsed_ns":latest["clock"]["monotonic_ns"]-origin["monotonic_ns"],
      "known_prefix_cgroup_cpu_ns":latest["cpu_usage_ns"]-origin["cpu_usage_ns"],
      "h_started_to_terminal_unix_ms":runtime_exit["at_unix_ms"]-runtime_start["at_unix_ms"],
      "h_wall_clock_interval_is_not_complete_scientific_cost":True,
      "final_scientific_active_ns":None,"final_cgroup_cpu_ns":None,"physical_write_bytes":None,
      "terminal_presence":terminal_presence,"closed_generation_records":0,"closed_complete_units":0,
      "closure_scope":"Frozen bootstrap loop has only four starts, three returns; all eight bootstrap iterations are required before StudyChain creation. No selections or E gate reached.",
      "learner_E_release_observed":False,"learner_E_model_calls_observed":0,
      "E_scope":"No E release/invocation record; curator catalog may retain identity metadata. No E payload, label or metric is semantically read by this collector.",
      "parameter_updates_or_effect_comparison":None,"cancellation_is_not_negative_learning_effect":True,
      "source_88_equal_frozen_after_cancel":True,"final_candidate_source_guard_from_run_missing":True,
      "collection_candidate_imports":0,"collection_models":0,"collection_Reader":0,"collection_native":0}
    put(out/"OBSERVED_PARTIAL_EXECUTION_V1.json",enc(obs))
    for n in ("BEGIN.json","OBSERVED_PARTIAL_EXECUTION_V1.json"):
        p=out/n;pin,s=identity(p);r={"member":"collection-result/"+n,"original_path":str(p),"original":pin,"stat_before":s};rows.append(r);known[r["member"]]=r;total+=pin["bytes"]
    manifest={"schema":"hepta.research.cancelled-study-byte-archive.v1","files":rows,
      "source_frozen_manifest":inv["source_manifest"],"original_roots":{k:str(v) for k,v in roots.items()},
      "all_files_from_cancelled_study_included":True,"all_original_runtime_control_files_included":True,
      "source_88_included":True,"external_dataset_source_opened":False,"E_semantic_reads":0,
      "source_frontiers_and_bytes_verified_before_after":True,"candidate_imports":0,"new_scientific_calls":0,
      "stat_identity_scope":"Files, modes and timestamps are recorded. Archive regular members contain exact bytes; empty directories and inode identity are not recreated.",
      "payload_copy_scope":"Existing study bytes only, including model inputs/outputs and asset binaries, copied as opaque evidence. No dataset source traversal or content evaluation."}
    mr=enc(manifest);put(out/"ARCHIVE_MANIFEST_V1.json",mr)
    target=out/"CANCELLED_STUDY_RAW_V1.tar.gz"
    with target.open("xb") as f:
        with gzip.GzipFile(fileobj=f,mode="wb",mtime=0,compresslevel=6) as gz:
            with tarfile.open(fileobj=gz,mode="w",format=tarfile.PAX_FORMAT) as tar:
                for r in sorted(rows,key=lambda x:x["member"]):
                    p=pathlib.Path(r["original_path"]);need(st(regular(p))==r["stat_before"],"before archive stat")
                    ti=tarfile.TarInfo(r["member"]);ti.size=r["original"]["bytes"];ti.mode=0o600;ti.mtime=0
                    with p.open("rb") as src:tar.addfile(ti,src)
                ti=tarfile.TarInfo("MANIFEST.json");ti.size=len(mr);ti.mode=0o600;ti.mtime=0;tar.addfile(ti,io.BytesIO(mr))
        f.flush();os.fsync(f.fileno())
    need(target.stat().st_size<=MAX_ARCHIVE,"compressed evidence bound")
    seen=set()
    with tarfile.open(target,"r:gz") as tar:
        for item in tar:
            need(item.isfile() and item.name not in seen,"unique ordinary archive member");seen.add(item.name)
            member=tar.extractfile(item)
            if item.name=="MANIFEST.json":need(member.read()==mr,"manifest original bytes");continue
            need(item.name in known,"declared archive member");r=known[item.name];p=pathlib.Path(r["original_path"]);h=hashlib.sha256();n=0
            with p.open("rb") as original:
                while True:
                    a=member.read(1048576);b=original.read(1048576);need(a==b,"reopened archive byte equality")
                    if not a:break
                    h.update(a);n+=len(a)
            need(n==r["original"]["bytes"] and h.hexdigest()==r["original"]["sha256"],"reopened member identity")
    need(seen==set(known)|{"MANIFEST.json"},"every member present")
    for r in rows:
        pin,s=identity(pathlib.Path(r["original_path"]));need(pin==r["original"] and s==r["stat_before"],"all originals unchanged")
    for label,root in roots.items():need(frontier(root)==[r["relative"] for r in inv["roots"][label]],"whole source frontier unchanged")
    ap,_=identity(target);mp,_=identity(out/"ARCHIVE_MANIFEST_V1.json")
    partdir=out/"git-parts";partdir.mkdir();parts=[]
    with target.open("rb") as f:
        offset=0
        for i in range(1000):
            raw=f.read(480000)
            if not raw:break
            p=partdir/f"CANCELLED_STUDY_RAW_V1.tar.gz.part{i:04d}";put(p,raw)
            oid=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            parts.append({"index":i,"path":str(p),"offset":offset,"bytes":len(raw),"sha256":sha(raw),"git_blob_oid":oid});offset+=len(raw)
    need(offset==ap["bytes"],"all archive literal pieces")
    pp=out/"GIT_PARTS_MANIFEST_V1.json";put(pp,enc({"archive":ap,"part_bytes":480000,"parts":parts,"git_refs_changed":False}))
    summary={"schema":"hepta.research.cancelled-study-collection-result.v1","status":"PASS_READ_ONLY_COLLECTION",
      "original_scientific_status":"CANCELLED_INCOMPLETE_UNKNOWN_TAIL","archive":ap,"manifest":mp,
      "members":len(seen),"expanded_bytes":total+len(mr),"parts":len(parts),"parts_manifest":identity(pp)[0],
      "original_study_files":len(inv["roots"]["study"]),"source_88_unchanged":True,
      "every_archive_member_reopened_byte_equal":True,"original_file_stats_and_frontiers_unchanged":True,
      "observation":identity(out/"OBSERVED_PARTIAL_EXECUTION_V1.json")[0],
      "new_Reader":0,"new_native":0,"new_models":0,"E_semantic_reads":0,"git_refs_changed":False}
    put(out/"COLLECTION_RESULT_V1.json",enc(summary));print(json.dumps(summary,sort_keys=True))
if __name__=="__main__":main()
