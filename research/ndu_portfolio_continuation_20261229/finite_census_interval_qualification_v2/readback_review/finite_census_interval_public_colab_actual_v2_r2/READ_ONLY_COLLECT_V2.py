"""Read retained interval qualification artifacts; no candidate imports or solving."""
import base64,difflib,hashlib,json,os,resource,stat,sys,zipfile
from pathlib import Path
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
c=json.load(sys.stdin);root=Path(c["output"]);root.mkdir(mode=0o700,exist_ok=False)
pub=root/"public_review";pub.mkdir(mode=0o700)
checks=[]
def ck(name,ok):
    checks.append({"name":name,"passed":bool(ok)})
    if not ok:raise AssertionError(name)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(p,b):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(b)
    os.chmod(p,0o600);return {"path":str(p),**pin(b)}
def dump(p,x):return put(p,(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode())
def read(p):
    p=Path(p);s=p.lstat();ck("regular:"+str(p),stat.S_ISREG(s.st_mode) and s.st_nlink==1);return p.read_bytes()
put(root/"READ_ONLY_COLLECT_V2.py",c["collector_source"].encode())
put(root/"reader_history"/"READ_ONLY_COLLECT_V1.py",c["previous_collector_source"].encode())
put(root/"reader_history"/"REVISION_V2.patch","".join(difflib.unified_diff(c["previous_collector_source"].splitlines(True),c["collector_source"].splitlines(True),fromfile="READ_ONLY_COLLECT_V1.py",tofile="READ_ONLY_COLLECT_V2.py")).encode())
dump(root/"reader_history"/"READ_ONLY_FAILURE_V1.json",c["previous_readonly_failure"])
private_refs=[put(root/"private_lifecycle"/n,t.encode()) for n,t in c["private_originals"].items()]
members={};archive_rows=[];manifest_bytes=None;artifact_rows=[]
for row in c["outputs"]["files"]:
    b=read(row["path"]);ck("artifact-pin:"+row["name"],pin(b)=={k:row[k] for k in ("bytes","sha256")})
    artifact_rows.append({"original_path":row["path"],**put(root/"artifacts"/Path(row["path"]).name,b)})
    if row["name"].endswith(".zip"):
        with zipfile.ZipFile(row["path"]) as z:
            ck("archive-crc",z.testzip() is None);ck("archive-unique",len(z.namelist())==len(set(z.namelist()))==61)
            for i in z.infolist():
                rel=Path(i.filename);ck("archive-path:"+i.filename,not rel.is_absolute() and ".." not in rel.parts and not i.is_dir() and i.file_size<=2097152)
                data=z.read(i);ck("member-unique:"+i.filename,i.filename not in members)
                members[i.filename]=data;archive_rows.append({"member":i.filename,**put(pub/rel,data)})
    elif Path(row["name"]).name in ("QUALIFICATION.json","PARTIAL.json"):
        n="results/"+Path(row["name"]).name;members[n]=b;put(pub/n,b)
    elif Path(row["name"]).name=="delivery_manifest.json":manifest_bytes=b;put(pub/"delivery_manifest.json",b)
    else:raise ValueError("unexpected declared artifact")
for name,row in c["outputs"]["logs"].items():
    b=read(row["path"]);ck("platform-log:"+name,pin(b)=={k:row[k] for k in ("bytes","sha256")} and row["complete"] is True)
    put(pub/"platform"/(name+".log"),b)
m=json.loads(manifest_bytes);ck("manifest-self",m["own_bytes"]==len(manifest_bytes))
ck("all-original-members",len(m["originals"])==len(members)==63 and {x["member"] for x in m["originals"]}==set(members))
for row in m["originals"]:ck("original:"+row["member"],pin(members[row["member"]])=={k:row[k] for k in ("bytes","sha256")})
for k in ("passed","scientific_passed","artifact_verification_passed","complete_tree_quiescent","source_unchanged","direct_results_are_not_copied_or_archived","missing_original_results_are_not_synthesized"):
    ck("delivery:"+k,m[k] is True)
ck("no-results-in-zip",not any(x["member"].startswith("results/") for x in archive_rows))
archive=next(x for x in c["outputs"]["files"] if x["name"].endswith(".zip"))
ck("transport-archive-pin",all(archive[k]==m["transport_archive"][k] for k in ("bytes","sha256")))
q=json.loads(members["results/QUALIFICATION.json"]);receipt=json.loads(members["transport/RUN_RECEIPT.json"])
run_raw=members["transport/RUN_FREEZE_V1.json"];run=json.loads(run_raw)
packet_raw=members["transport/PACKET.json"];packet=json.loads(packet_raw)
ck("run-exact",pin(run_raw)==c["run_pin"]);ck("packet-exact",pin(packet_raw)==c["packet_pin"])
ck("packet-run",base64.b64decode(packet["run_b64"],validate=True)==run_raw and packet["run_sha256"]==c["run_pin"]["sha256"])
decl={x["relative_path"]:x for x in run["packet_files"]}
ck("46-packet",len(decl)==len(packet["files"])==46 and set(decl)=={x["relative_path"] for x in packet["files"]})
for row in packet["files"]:
    n=row["relative_path"];b=base64.b64decode(row["data_b64"],validate=True)
    ck("packet-member:"+n,b==members[n] and pin(b)=={k:decl[n][k] for k in ("bytes","sha256")})
for row in run["executed_transport_files"]:ck("control:"+row["name"],pin(members["transport/"+row["name"]])=={k:row[k] for k in ("bytes","sha256")})
before=json.loads(members["transport/SOURCE_BEFORE.json"]);after=json.loads(members["transport/SOURCE_AFTER.json"])
ck("source-before-after",before==after and len(before)==46)
for row,exp in zip(before,run["packet_files"]):ck("source-observed:"+exp["relative_path"],row["path"].endswith("/"+exp["relative_path"]) and all(row[k]==exp[k] for k in ("bytes","sha256")))
freeze_raw=members["source_root/SOURCE_FREEZE_V2.json"];freeze=json.loads(freeze_raw)
ck("science-freeze",pin(freeze_raw)==c["science_freeze_pin"] and len(freeze["files"])==13)
for row in freeze["files"]:ck("science-original:"+row["relative_path"],pin(members["source_root/"+row["relative_path"]])=={k:row[k] for k in ("bytes","sha256")})
ck("science-active",q["sources_before"]==q["sources_after"]==run["science_active_files"])
history=json.loads(members["source_history/v1/SOURCE_FREEZE_V1.json"])
ck("historical-v1-count",len(history["files"])==11)
for row in history["files"]:ck("historical-v1:"+row["relative_path"],pin(members["source_history/v1/"+row["relative_path"]])=={k:row[k] for k in ("bytes","sha256")})
records=q["records"];ck("48-records",q["expected_records"]==len(records)==48 and len({x["name"] for x in records})==48)
ck("38-positive",sum(x["kind"]=="positive" for x in records)==38)
ck("10-rejections",q["expected_rejections"]==sum(x["kind"]=="rejection" for x in records)==10 and all(x["entered"] is True for x in records if x["kind"]=="rejection"))
ck("seven-decimal110",sum(x.get("values",{}).get("reference_digits")==110 for x in records)==7)
ck("all-records",q["passed"] is True and all(x["passed"] is True for x in records) and q["retention_errors"]==[])
ck("partial-identical",members["results/PARTIAL.json"]==members["results/QUALIFICATION.json"])
ck("no-other-science",q["model_calls"]==q["native_calls"]==q["training_updates"]==q["scientific_dataset_reads"]==0 and q["authority"]=="DENY_ALL" and q["source_version"]=="V2")
ck("work-limits-frozen",q["work_limits"]==run["original_work_limits"])
for k,v in q["elementary_work"].items():ck("work:"+k,type(v) is int and 0<=v<=q["work_limits"]["elementary"][k])
ck("isqrt-work",0<=q["arithmetic_work"]["integer_square_root_calls"]<=q["work_limits"]["integer_square_root_calls"])
child=json.loads(members["transport/CHILD_RECEIPT.json"]);sup=json.loads(members["transport/SUPERVISION_RECEIPT.json"])
ck("AS512MiB",q["resources"]["rlimit_as"]==child["rlimit_as"]==sup["per_process_rlimit_as"]==[536870912,536870912])
ck("one-affinity",len(q["resources"]["affinity"])==len(child["affinity"])==len(sup["affinity"])==1)
ck("FSIZE2MiB",child["rlimit_fsize"]==[2097152,2097152])
ck("child-returned",child["entry_returned"] is True and child.get("primary_error") is None and child["torch_modules_loaded"] is False)
ck("tree-stopped",sup["passed"] is True and sup["complete_tree_quiescent"] is True and sup["cleanup"]["complete"] is True and sup["subreaper_readback"] is True and sup["scientific_exit_code"]==0 and sup["scientific_timeout"] is False and sup["error"] is None)
ck("single-child",sup["all_reaped"]==[{"pid":child["pid"],"returncode":0}] and sup["adopted_descendants"]==[] and sup["leader_left_descendants"] is False)
ck("science-time",sup["scientific_deadline_seconds"]==180 and sup["scientific_seconds"]<180 and q["qualification_phase_seconds"]<120)
ck("receipt-all-gates",receipt["scientific_passed"] is True and all(v is True for v in receipt["scientific_gates"].values()) and receipt.get("primary_error") is None)
ck("receipt-result-pin",all(receipt["qualification"][k]==pin(members["results/QUALIFICATION.json"])[k] for k in ("bytes","sha256")))
ck("aggregate-unproved",receipt["provider_aggregate_memory_claim"] is False and child["aggregate_memory_enforcement_claim"] is False)
source=read(c["source"]["path"]);ck("actual-upload-source",pin(source)=={k:c["source"][k] for k in ("bytes","sha256")});put(pub/"executed_outer_source.py",source)
work_bytes=sum(x["bytes"] for x in m["worker_tree_files_before_this_manifest"])+len(manifest_bytes)
user_bytes=sum(x["bytes"] for x in c["outputs"]["files"]);outer_bytes=sum(x["bytes"] for x in c["outputs"]["logs"].values())
ck("worker-total",work_bytes==m["worker_tree_bytes_including_originals_archive_manifest"]==sum(len(b) for b in members.values())+archive["bytes"]+len(manifest_bytes))
ck("science-and-transport",m["scientific_original_bytes"]==sum(len(b) for n,b in members.items() if n.startswith("results/")) and m["transport_original_bytes"]==sum(len(b) for n,b in members.items() if not n.startswith("results/")))
ck("user-artifacts",m["artifact_count_including_this_manifest"]==4 and user_bytes==m["returned_user_artifacts_including_manifest_bytes"]<=m["returned_user_artifacts_limit_bytes"])
ck("outer128KiB",outer_bytes<=131072)
actual_inclusive=work_bytes+len(source)+outer_bytes
ck("all8MiB",actual_inclusive<=m["retained_upper_bytes_including_uploaded_source_and_outer_reserves"]<=8388608)
ck("reserves",m["retained_upper_bytes_including_uploaded_source_and_outer_reserves"]==work_bytes+262144+131072 and len(source)<=262144)
ck("formal-collect8MiB",user_bytes+outer_bytes<=8388608)
terminal_rows=[json.loads(line) for line in Path(c["outputs"]["logs"]["stdout"]["path"]).read_text().splitlines() if line.strip()]
ck("two-platform-json-lines",len(terminal_rows)==2)
terminal,entry_terminal=terminal_rows
ck("outer-passed",terminal["passed"] is True and terminal["scientific_passed"] is True and terminal["complete_tree_quiescent"] is True)
ck("outer-entry-returned",entry_terminal["schema"]=="hepta.finite-census-interval-public-entry.v1" and entry_terminal["driver_returncode"]==0 and entry_terminal["resident_kernel_limits_modified"] is False)
life=c["public_lifecycle"];ck("formal-collected",life["state"]=="COLLECTED" and life["outcome"]["compute_succeeded"] is True and c["outputs"]["missing_expected_artifacts"]==[])
ck("one-submit-release",life["receipts"]["run"]["submit_attempts"]==1 and life["receipts"]["release"]["release_submit_attempts"]==1 and life["effects"]["release"]["status"]=="confirmed" and life["receipts"]["observation"]["cloud_execution_stopped"] is True)
life_pin=dump(pub/"PUBLIC_LIFECYCLE_V1.json",life)
for row in c["outputs"]["files"]:ck("original-after:"+row["name"],pin(Path(row["path"]).read_bytes())=={k:row[k] for k in ("bytes","sha256")})
review=dump(root/"ARTIFACT_REVIEW_V1.json",{"schema":"hepta.interval48-public-original-readback.v1","passed":True,"checks":checks,"archive_members":archive_rows,"originals":m["originals"],"formal_artifact_originals":artifact_rows,"private_lifecycle_originals":private_refs,"science_rerun":False,"candidate_imports":0})
summary={"schema":"hepta.interval48-actual-safe-summary.v1","passed":True,"request_id":life["request_id"],"execute_job":c["execute_job"],"collect_job":c["collect_job"],"counts":{"records":48,"positive":38,"rejections":10,"decimal110":7,"packet_files":46,"active_science_files":13,"historical_v1_files":11,"archive_members":61,"all_originals":63},"qualification":{k:v for k,v in q.items() if k not in ("records","sources_before","sources_after","module_origins")},"record_readout":[{k:v for k,v in x.items() if k!="values"} for x in records],"resources":{"python":child["python"],"affinity":child["affinity"],"address_space_soft_hard":child["rlimit_as"],"file_size_soft_hard":child["rlimit_fsize"],"aggregate_memory_enforcement_proven":False},"timing":{"scientific_phase_seconds":q["qualification_phase_seconds"],"entry_before_report_seconds":q["wall_seconds_before_report_write"],"child_seconds":child["child_seconds"],"supervision_seconds":sup["scientific_seconds"],"driver_before_archival_seconds":receipt["driver_before_archival_seconds"]},"capacity":{"worker_raw_plus_archive_manifest_bytes":work_bytes,"actual_uploaded_source_bytes":len(source),"actual_platform_stream_bytes":outer_bytes,"actual_worker_source_platform_inclusive_bytes":actual_inclusive,"frozen_inclusive_limit_bytes":8388608,"reserved_inclusive_upper_bytes":m["retained_upper_bytes_including_uploaded_source_and_outer_reserves"],"user_artifacts_bytes":user_bytes,"formal_collect_including_streams_bytes":user_bytes+outer_bytes,"outer_stream_limit_bytes":131072},"public_root":str(pub),"qualification":{**{k:v for k,v in q.items() if k not in ("records","sources_before","sources_after","module_origins")},"pin":pin(members["results/QUALIFICATION.json"])},"run_receipt_pin":pin(members["transport/RUN_RECEIPT.json"]),"artifact_review":review,"lifecycle":life_pin,"prearchive_receipt_note":"Original artifact_collection_complete=false is unchanged; delivery and formal COLLECTED establish later collection.","scope":"Fixed 2^256 interval grid for declared NDU parameters; no cryptographic task. Only declared 48 cases and seven Decimal110 reference comparisons; no dataset/model/native/training. V1 ideal rational target was not executed.","no_scientific_rerun":True}
s=dump(root/"RESULT_SUMMARY_V1.json",summary)
print(json.dumps({"passed":True,"summary":s,"artifact_review":review,"lifecycle":life_pin,"public_root":str(pub),"qualification":pin(members["results/QUALIFICATION.json"]),"run_receipt":pin(members["transport/RUN_RECEIPT.json"]),"checks":len(checks),"capacity":summary["capacity"]},sort_keys=True))
