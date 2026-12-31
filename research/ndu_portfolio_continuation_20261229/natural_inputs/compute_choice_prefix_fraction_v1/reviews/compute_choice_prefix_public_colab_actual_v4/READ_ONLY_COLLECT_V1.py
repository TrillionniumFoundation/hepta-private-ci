"""Read retained public bytes only; never import or rerun qualification code."""
import base64, hashlib, json, os, resource, stat, sys, zipfile
from pathlib import Path
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
cfg = json.load(sys.stdin)
root = Path(cfg["output"])
root.mkdir(mode=0o700, exist_ok=False)
public = root / "public_review"; public.mkdir(mode=0o700)
art = root / "artifacts"; art.mkdir(mode=0o700)
private = root / "private_lifecycle"; private.mkdir(mode=0o700)
checks = []
def check(name, passed):
    checks.append({"name":name,"passed":bool(passed)})
    if not passed: raise AssertionError(name)
def pin(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def write(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as f: f.write(data)
    os.chmod(path,0o600)
    return {"path":str(path),**pin(data)}
def dump(path, value):
    return write(path,(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def raw(path):
    p=Path(path);s=p.lstat()
    check("regular:"+str(p),stat.S_ISREG(s.st_mode) and s.st_nlink==1)
    return p.read_bytes()
write(root/"READ_ONLY_COLLECT_V1.py",cfg["collector_source"].encode())
private_refs=[]
for name, text in cfg["private_originals"].items():
    private_refs.append(write(private/name,text.encode()))
artifacts=[]; originals={}; archive_members={}
for row in cfg["outputs"]["files"]:
    data=raw(row["path"])
    check("collected-artifact:"+row["name"],pin(data)=={"bytes":row["bytes"],"sha256":row["sha256"]})
    kept=write(art/Path(row["name"]).name,data);artifacts.append({**kept,"name":row["name"],"original_path":row["path"]})
    if Path(row["name"]).suffix==".zip":
        with zipfile.ZipFile(Path(row["path"])) as z:
            check("zip-crc:"+row["name"],z.testzip() is None)
            names=z.namelist()
            check("zip-unique:"+row["name"],len(names)==len(set(names)) and len(names)<=512)
            members=[]
            for i in z.infolist():
                n=Path(i.filename)
                check("zip-path:"+i.filename,not n.is_absolute() and ".." not in n.parts and not i.is_dir() and i.file_size<=33554432)
                data=z.read(i)
                check("member-unique:"+i.filename,i.filename not in originals)
                originals[i.filename]=data
                item=write(public/n,data);members.append({"member":i.filename,**item})
            archive_members[Path(row["name"]).name]=members
for name,row in cfg["outputs"]["logs"].items():
    data=raw(row["path"])
    check("platform-log:"+name,pin(data)=={"bytes":row["bytes"],"sha256":row["sha256"]} and row["complete"] is True and len(data)<=8388608)
    write(public/"platform"/(name+".log"),data)
manifest_bytes=raw(next(x["path"] for x in cfg["outputs"]["files"] if x["name"].endswith("delivery_manifest.json")))
manifest=json.loads(manifest_bytes)
write(public/"delivery_manifest.json",manifest_bytes)
check("delivery-original-count",len(manifest["originals"])==len(originals)==190)
check("delivery-exact-member-set",set(x["member"] for x in manifest["originals"])==set(originals))
for row in manifest["originals"]:
    check("manifest-member:"+row["member"],pin(originals[row["member"]])=={"bytes":row["bytes"],"sha256":row["sha256"]})
for row in manifest["archives"]:
    matched=[x for x in artifacts if Path(x["name"]).name==Path(row["path"]).name]
    check("manifest-archive:"+row["path"],len(matched)==1 and all(matched[0][k]==row[k] for k in ("bytes","sha256")))
check("manifest-self-bytes",manifest["own_bytes"]==len(manifest_bytes))
for key in ("passed","scientific_passed","artifact_verification_passed","complete_tree_quiescent","source_unchanged"):
    check("delivery-gate:"+key,manifest[key] is True)
q=json.loads(originals["results/QUALIFICATION.json"])
partial=json.loads(originals["results/PARTIAL.json"])
run_receipt=json.loads(originals["transport/RUN_RECEIPT.json"])
run_bytes=originals["transport/RUN_FREEZE_V1.json"];run=json.loads(run_bytes)
packet_bytes=originals["transport/PACKET.json"];packet=json.loads(packet_bytes)
check("run-frozen",pin(run_bytes)==cfg["run_pin"])
check("packet-frozen",pin(packet_bytes)==cfg["packet_pin"])
check("packet-exact-run",base64.b64decode(packet["run_b64"],validate=True)==run_bytes and packet["run_sha256"]==cfg["run_pin"]["sha256"])
check("packet-count",len(packet["files"])==len(run["packet_files"])==173)
expected={x["relative_path"]:x for x in run["packet_files"]}
check("packet-set",set(expected)=={x["relative_path"] for x in packet["files"]})
for row in packet["files"]:
    n=row["relative_path"];data=base64.b64decode(row["data_b64"],validate=True)
    check("packet-original:"+n,data==originals[n])
    check("packet-pin:"+n,pin(data)=={k:expected[n][k] for k in ("bytes","sha256")})
for row in run["executed_transport_files"]:
    check("control-pin:"+row["name"],pin(originals["transport/"+row["name"]])=={k:row[k] for k in ("bytes","sha256")})
before=json.loads(originals["transport/SOURCE_BEFORE.json"])
after=json.loads(originals["transport/SOURCE_AFTER.json"])
check("source-before-after",before==after and len(before)==173)
for row, declaration in zip(before,run["packet_files"]):
    check("source-observation:"+declaration["relative_path"],row["path"].endswith("/"+declaration["relative_path"]) and all(row[k]==declaration[k] for k in ("bytes","sha256")))
original_freeze=json.loads(originals["metadata/SOURCE_FREEZE_ORIGINAL_V1.json"])
execution_freeze=json.loads(originals["source_root/SOURCE_FREEZE_EXECUTION_V1.json"])
check("original-freeze-pin",pin(originals["metadata/SOURCE_FREEZE_ORIGINAL_V1.json"])==cfg["original_freeze_pin"])
check("execution-freeze-pin",pin(originals["source_root/SOURCE_FREEZE_EXECUTION_V1.json"])==cfg["execution_freeze_pin"])
relocated=json.loads(json.dumps(original_freeze))
check("basis-count",len(relocated["basis"])==len(execution_freeze["basis"])==len(run["basis_files"])==141)
for old,new in zip(relocated["basis"],execution_freeze["basis"]): old["path"]=new["path"]
check("freeze-path-only",relocated==execution_freeze)
check("science-active-identities",q["sources_before"]==q["sources_after"]==run["science_active_files"] and len(q["sources_before"])==10)
check("qualification-counts",q["expected_records"]==len(q["records"])==20 and q["expected_rejections"]==12)
check("qualification-kinds",sum(x["kind"]=="positive" for x in q["records"])==8 and sum(x["kind"]=="rejection" for x in q["records"])==12)
check("qualification-passed",q["passed"] is True and all(x["passed"] is True for x in q["records"]) and q["retention_errors"]==[])
check("qualification-names-unique",len({x["name"] for x in q["records"]})==20)
check("partial-records",partial["records"]==q["records"])
check("no-unauthorized-science",q["model_calls"]==q["native_calls"]==q["numeric_roots"]==0 and q["authority"]=="DENY_ALL" and q["actual_owner_route_qualified"] is False)
child=json.loads(originals["transport/CHILD_RECEIPT.json"])
sup=json.loads(originals["transport/SUPERVISION_RECEIPT.json"])
check("as128",q["resources"]["rlimit_as"]==child["rlimit_as"]==sup["per_process_rlimit_as"]==[134217728,134217728])
check("one-cpu",len(q["resources"]["affinity"])==len(child["affinity"])==len(sup["affinity"])==1)
check("fsize2m",child["rlimit_fsize"]==[2097152,2097152])
check("no-torch",child["torch_modules_loaded"] is False)
check("child-returned",child["entry_returned"] is True)
check("tree-terminal",sup["passed"] is True and sup["complete_tree_quiescent"] is True and sup["cleanup"]["complete"] is True and sup["scientific_exit_code"]==0 and sup["scientific_timeout"] is False and sup["error"] is None and sup["subreaper_readback"] is True)
check("single-scientific-leader",sup["all_reaped"]==[{"pid":child["pid"],"returncode":0}] and sup["adopted_descendants"]==[] and sup["leader_left_descendants"] is False)
check("science-deadline",sup["scientific_deadline_seconds"]==20 and sup["scientific_seconds"]<20 and q["wall_seconds"]<10)
check("receipt-gates",run_receipt["scientific_passed"] is True and run_receipt["complete_tree_quiescent"] is True and all(v is True for v in run_receipt["scientific_gates"].values()) and run_receipt.get("primary_error") is None)
check("receipt-qualification-pin",all(run_receipt["qualification"][k]==pin(originals["results/QUALIFICATION.json"])[k] for k in ("bytes","sha256")))
check("receipt-child-pin",all(run_receipt["child_receipt"][k]==pin(originals["transport/CHILD_RECEIPT.json"])[k] for k in ("bytes","sha256")))
check("aggregate-not-claimed",run_receipt["provider_aggregate_memory_claim"] is False and child["aggregate_memory_enforcement_claim"] is False)
user_bytes=sum(x["bytes"] for x in cfg["outputs"]["files"])
log_bytes=sum(x["bytes"] for x in cfg["outputs"]["logs"].values())
worker_bytes=sum(x["bytes"] for x in manifest["worker_tree_files_before_this_manifest"])+len(manifest_bytes)
check("user-capacity",user_bytes==manifest["returned_user_artifacts_including_manifest_bytes"] and user_bytes<=25165824)
check("worker-capacity",worker_bytes==manifest["worker_tree_bytes_including_originals_archives_and_manifest"] and worker_bytes<=50331648)
check("worker-raw-capacity",worker_bytes==sum(len(x) for x in originals.values())+user_bytes)
check("collect-capacity",user_bytes+log_bytes<=41943040)
check("raw-science-bound",sum(len(v) for n,v in originals.items() if n.startswith("results/"))==manifest["scientific_original_bytes"]<=6291456)
check("raw-transport-bound",sum(len(v) for n,v in originals.items() if not n.startswith("results/"))==manifest["transport_original_bytes"]<=16777216)
stdout=Path(cfg["outputs"]["logs"]["stdout"]["path"]).read_text()
terminal=json.loads(stdout)
check("outer-terminal",terminal["passed"] is True and terminal["scientific_passed"] is True and terminal["complete_tree_quiescent"] is True)
check("outer-manifest-pin",all(terminal["delivery_manifest"][k]==pin(manifest_bytes)[k] for k in ("bytes","sha256")))
source=raw(cfg["source"]["path"])
check("actual-uploaded-source",pin(source)=={k:cfg["source"][k] for k in ("bytes","sha256")})
write(public/"executed_outer_source.py",source)
lifecycle=cfg["public_lifecycle"]
check("formal-collected",lifecycle["state"]=="COLLECTED" and lifecycle["outcome"]["compute_succeeded"] is True and cfg["outputs"]["missing_expected_artifacts"]==[])
check("formal-once-released",lifecycle["receipts"]["run"]["submit_attempts"]==1 and lifecycle["receipts"]["release"]["release_submit_attempts"]==1 and lifecycle["effects"]["release"]["status"]=="confirmed" and lifecycle["receipts"]["observation"]["cloud_execution_stopped"] is True)
life=dump(public/"PUBLIC_LIFECYCLE_V1.json",lifecycle)
archive_review={"schema":"hepta.compute-prefix-original-readback.v1","passed":True,"checks":checks,"archive_members":archive_members,"all_members":len(originals),"archive_crc_checked":True,"private_lifecycle_originals":private_refs,"no_science_rerun":True,"no_candidate_import":True}
review=dump(root/"ARTIFACT_REVIEW_V1.json",archive_review)
summary={"schema":"hepta.compute-prefix-actual-safe-summary.v1","passed":True,"request_id":lifecycle["request_id"],"authoritative_execute_job":cfg["execute_job"],"authoritative_collect_job":cfg["collect_job"],"counts":{"records":20,"positive":8,"rejections":12,"model_calls":0,"native_calls":0,"numeric_roots":0,"original_source_files":151,"packet_members":173,"archive_members":190},"qualification":{k:v for k,v in q.items() if k not in ("records","sources_before","sources_after")},"records":[{k:v for k,v in x.items() if k!="details"} for x in q["records"]],"timing":{"qualification_seconds":q["wall_seconds"],"child_seconds":child["child_seconds"],"supervision_seconds":sup["scientific_seconds"],"driver_before_archival_seconds":run_receipt["driver_before_archival_seconds"],"outer_terminal_driver_seconds":terminal["driver_seconds"]},"resources":{"affinity":child["affinity"],"address_space_soft_hard":child["rlimit_as"],"file_size_soft_hard":child["rlimit_fsize"],"aggregate_memory_enforcement_proven":False,"python":child["python"]},"capacity":{"scientific_original_bytes":manifest["scientific_original_bytes"],"transport_original_bytes":manifest["transport_original_bytes"],"worker_tree_including_raw_archives_manifest_bytes":worker_bytes,"worker_tree_limit_bytes":50331648,"returned_user_artifacts_including_manifest_bytes":user_bytes,"returned_user_artifacts_limit_bytes":25165824,"platform_log_bytes":log_bytes,"final_collect_including_platform_bytes":user_bytes+log_bytes,"final_collect_limit_bytes":41943040},"public_root":str(public),"qualification_pin":pin(originals["results/QUALIFICATION.json"]),"run_receipt_pin":pin(originals["transport/RUN_RECEIPT.json"]),"artifact_review":review,"lifecycle":life,"originals_preserved":True,"run_receipt_collection_flag_note":"RUN_RECEIPT is the unchanged pre-archive snapshot with artifact_collection_complete=false. Delivery manifest, independent readback and formal COLLECTED state establish subsequent collection; the original is not rewritten.","scope":"20 fixed pure-Fraction interface cases only; authority remains DENY_ALL and actual_owner_route_qualified remains false.","no_scientific_rerun":True}
s=dump(root/"RESULT_SUMMARY_V1.json",summary)
dump(root/"ORIGINAL_INPUT_IDENTITIES_V1.json",{"artifacts":artifacts,"outer_source":cfg["source"],"all_originals_rechecked":True})
for row in cfg["outputs"]["files"]:
    check("artifact-after:"+row["name"],pin(Path(row["path"]).read_bytes())=={"bytes":row["bytes"],"sha256":row["sha256"]})
print(json.dumps({"passed":True,"summary":s,"artifact_review":review,"lifecycle":life,"public_root":str(public),"qualification":pin(originals["results/QUALIFICATION.json"]),"run_receipt":pin(originals["transport/RUN_RECEIPT.json"]),"checks":len(checks),"collected_bytes":user_bytes+log_bytes},sort_keys=True))
