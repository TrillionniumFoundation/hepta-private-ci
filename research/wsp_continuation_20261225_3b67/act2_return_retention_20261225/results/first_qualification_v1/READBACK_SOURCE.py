import ast,hashlib,json,os,sys,traceback,zipfile
from pathlib import Path
q=json.load(sys.stdin)
root=Path(q["root"]);original=root/"first_qualification_v1"
out=root/"first_qualification_v1_readback";out.mkdir(exist_ok=False)
def raw_json(x):
 return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb",buffering=0) as f:
  view=memoryview(raw)
  while view:
   n=f.write(view)
   if not isinstance(n,int) or not 0<n<=len(view):raise OSError("invalid short write")
   view=view[n:]
  os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise OSError("readback byte mismatch")
def save(name,obj):put(out/name,raw_json(obj))
def need(value,message):
 if not value:raise ValueError(message)
try:
 for name,raw in q["control_texts"].items():put(out/("controls/"+name),raw.encode())
 save("READONLY_REQUEST.json",{k:v for k,v in q.items() if k!="control_texts"})
 status=json.loads(q["control_texts"]["H_STATUS.original.json"])
 stream=json.loads(q["control_texts"]["H_READ.original.json"])
 need(status["job_id"]==q["job_id"] and status["exit_code"]==0 and status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"] and not status["timed_out"],"authoritative successful terminal")
 need(all(not x for x in status["log_truncated"].values()) and all(status["log_synced"].values()),"complete durable logs")
 for kind in ("stdout","stderr"):
  s=stream[kind]
  need(s["offset"]==0 and s["eof"] and s["size"]==len(bytes.fromhex(s["bytes_hex"])) and bytes.fromhex(s["bytes_hex"]).decode()==s["text"],"exact retained control stream")
 archive=root/"first_qualification_v1.original.zip"
 packed=archive.read_bytes()
 need(identity(packed)==q["original_archive"],"fixed archive identity")
 with zipfile.ZipFile(archive) as z:
  names=z.namelist()
  need(len(names)==len(set(names))==310 and z.testzip() is None,"complete unique original archive")
  blobs={name:z.read(name) for name in names}
 outer=json.loads(blobs["FILE_MANIFEST.json"])
 need(set(blobs)==set(outer["files"])|{"FILE_MANIFEST.json"} and not outer.get("inventory_errors"),"outer manifest exact set")
 for name,wanted in outer["files"].items():
  need(identity(blobs[name])==wanted and (original/name).read_bytes()==blobs[name],"archived/disk bytes: "+name)
 def nested(prefix,filename,expected=None):
  raw=blobs[prefix+filename]
  if expected:need(identity(raw)["sha256"]==expected,"nested manifest identity")
  m=json.loads(raw)
  for name,wanted in m["files"].items():need(identity(blobs[prefix+name])==wanted,"nested member: "+prefix+name)
  return m
 science=nested("science/","FILE_MANIFEST.json")
 source=nested("source/","SOURCE_MANIFEST.json",q["source_manifest"])
 executor=nested("executor/","EXECUTOR_MANIFEST.json",q["executor_manifest"])
 need(science.get("finalization_errors")==[],"science finalization")
 result=json.loads(blobs["science/data/RESULT.json"])
 process=json.loads(blobs["science/PROCESS.json"])
 admission=json.loads(blobs["science/ADMISSION.json"])
 need(result["passed"] is True and result["status"]=="passed" and result["role"]=="qualify" and result["source_commit"]==q["commit"] and result["source_manifest"]==q["source_manifest"],"result source success")
 need(process["status"]=="PASSED" and process["error"] is None and process["finalization_errors"]==[] and "science/FAILURE.json" not in blobs,"child complete success")
 need(admission["requested_limits"]==admission["actual_limits"] and len(admission["affinity"])==1 and admission["actual_nice"]==15 and admission["torch_or_numpy_imported"] is False,"actual resource and package admission")
 need(admission["source_commit"]==q["commit"] and admission["source_manifest"]==q["source_manifest"],"admission source")
 for key in ("actual_model_calls","actual_Torch_imports","actual_HIA_calls","original_72_capture_replays"):need(result[key]==0,"zero actual operations")
 parsed=ast.parse(blobs["source/QUALIFY_PREFIX.py"].decode())
 expected=ast.literal_eval(next(n.value for n in parsed.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="CASES" for t in n.targets)))
 need(len(expected)==len(result["records"])==result["fixtures"]==16,"complete sixteen cases")
 totals={"observed_returns":0,"complete_return_records":0,"accepted_returns":0}
 raw_checks=[];case_summary=[];counter_totals={k:0 for k in result["counts"]}
 for expected_row,r in zip(expected,result["records"]):
  name,observed,completed,accepted=expected_row
  need(r["fixture"]==name,"case order")
  prefix="science/data/"+name+"/"
  need(json.loads(blobs[prefix+"CASE.before_assert.json"])==r,"complete before-assert original")
  need(json.loads(blobs[prefix+"prefix/SUMMARY.json"])==r["prefix"],"preserved prefix summary")
  need([r["prefix"][k] for k in totals]==[observed,completed,accepted],"exact per-case counters")
  need((r["error"] is None)==(name in ("success","short_write_success")),"fixed per-case outcome")
  need(r["prefix"]["original_call_counts"]==r["counts"],"unrefunded original counts")
  for rel,pin in r["files"].items():need(identity(blobs[prefix+rel])==pin,"case file identity")
  actual=r["actual_virtual_returns"]
  need(len(actual)==observed,"all observed returned words")
  complete_count=accept_count=0
  for i,value in enumerate(actual):
   stem=prefix+"prefix/return_%04d"%i
   metadata=json.loads(blobs[stem+".metadata.json"])
   need(metadata["kind"]==value["kind"] and metadata["serial"]==i,"returned identity")
   need(metadata["representation"]["dtype"]==value["dtype"] and metadata["representation"]["shape"]==value["shape"],"exact returned shape/dtype metadata")
   need(metadata["binding"]==r["prefix"]["binding"] and metadata["context"]=={"index":0,"feature":identity(bytes(1024)),"parameter_words":{"synthetic_parameter_identity":identity(b"fixed fake")}},"same fixed input/parameter identity")
   present=stem+".complete.json" in blobs
   raw=blobs.get(stem+".returned.bin")
   if present:
    c=json.loads(blobs[stem+".complete.json"])
    need(c["validated"] is False and c["bytes_fsynced_and_readback_verified"] is True,"complete-before-accept marker")
    need(raw is not None and raw.hex()==value["raw_hex"],"full original returned bytes")
    need(c["metadata"]==identity(blobs[stem+".metadata.json"]) and c["returned_bytes"]==identity(raw),"completion binds exact metadata and raw bytes")
    complete_count+=1
   else:
    need(name in ("A_capture_fails","A_non_cpu_capture_fails","A_partial_write_fails") and i==1,"only predeclared incomplete return")
    if raw is None:need(name in ("A_capture_fails","A_non_cpu_capture_fails"),"declared missing capture")
    else:need(name=="A_partial_write_fails" and raw.hex()==value["raw_hex"][:4],"exact two-byte partial suffix")
   accepted_now=stem+".accepted.json" in blobs
   if accepted_now:
    need(present and json.loads(blobs[stem+".accepted.json"])["post_return_checks_passed"] is True,"accepted implies retained completion")
    accept_count+=1
   raw_checks.append({"fixture":name,"serial":i,"kind":value["kind"],"complete":present,"accepted":accepted_now,"raw_bytes":None if raw is None else len(raw),"raw_sha256":None if raw is None else hashlib.sha256(raw).hexdigest()})
  need(complete_count==completed and accept_count==accepted,"actual completion/accept files")
  for k in totals:totals[k]+=r["prefix"][k]
  for k in counter_totals:counter_totals[k]+=r["counts"][k]
  if name=="short_write_success":need(r["io_counts"]["short_write_calls"]>completed,"short write loop evidence")
  if name=="A_throws":need(r["counts"]["A_linear_intents"]==1 and r["counts"]["A_linear_returns"]==0,"throw-before-return preserves attempted cost")
  if name.endswith("_nonfinite"):
   bad=next(v for v in actual if v["kind"]==name.split("_")[0])
   need(bad["raw_hex"].startswith("4523c17f"),"exact noncanonical NaN payload")
  case_summary.append({"fixture":name,"observed_returns":observed,"complete_return_records":completed,"accepted_returns":accepted,"error":r["error"],"counts":r["counts"],"io_counts":r["io_counts"]})
 need(totals==result["prefix_totals"]=={"observed_returns":46,"complete_return_records":43,"accepted_returns":33},"aggregate prefix count")
 need(counter_totals==result["counts"],"aggregate original counter")
 virtual=counter_totals["head_intents"]+counter_totals["base_hook_returns"]+counter_totals["A_linear_intents"]+counter_totals["B_linear_intents"]
 need(virtual==result["virtual_operator_intents_including_base"]==56,"complete attempt count")
 receipt=json.loads((root/"first_qualification_v1.RECEIPT.json").read_bytes())
 need(receipt["passed"] is True and receipt["archive"]["archive_record"]==q["original_archive"] and receipt["finalization_errors"]==[],"outer receipt")
 public=out/"public";public.mkdir()
 def publish(name,raw):put(public/name,raw)
 for src,dest in [("science/data/RESULT.json","RESULT.original.json"),("science/ADMISSION.json","ADMISSION.original.json"),("science/PROCESS.json","PROCESS.original.json"),("science/FILE_MANIFEST.json","SCIENCE_FILE_MANIFEST.original.json"),("EXECUTION.json","EXECUTION.original.json"),("FILE_MANIFEST.json","OUTER_FILE_MANIFEST.original.json")]:
  publish(dest,blobs[src])
 publish("RECEIPT.original.json",(root/"first_qualification_v1.RECEIPT.json").read_bytes())
 for name in ("H_STATUS.original.json","H_READ.original.json"):publish(name,q["control_texts"][name].encode())
 publish("ROOT_ACTUAL_PUBLICATION.original.json",(root/"ROOT_ACTUAL_PUBLICATION_e93214e0.json").read_bytes())
 publish("FIRST_REQUEST.original.json",(root/"FIRST_QUALIFICATION_REQUEST.json").read_bytes())
 reconciliation={"schema":"hepta.act2-return-prefix.readonly-original-reconciliation.v1","passed":True,"source_commit":q["commit"],"source_manifest":q["source_manifest"],"executor_manifest":q["executor_manifest"],"actual_job_id":q["job_id"],"original_archive":q["original_archive"],"outer_payloads":309,"archive_members":310,"science_payloads":len(science["files"]),"source_payloads":len(source["files"]),"executor_payloads":len(executor["files"]),"complete_archived_and_disk_bytes_verified":True,"all_nested_manifests_verified":True,"actual_h_status_exit0_durable":True,"fixtures":case_summary,"raw_returns":raw_checks,"prefix_totals":totals,"counts":counter_totals,"virtual_operator_intents":virtual,"new_qualification_or_model_invocations":0,"candidate_imports":0,"readback_scope":"Stdlib read of saved originals and exact words only; no callback, Tensor, model, HIA or qualification replay.","initial_connector_preview_error":q["preview_error"]}
 publish("READONLY_ARCHIVE_CHECK.json",raw_json(reconciliation))
 report="# ACT2 返回前缀保全：首次纯资格\n\n冻结提交 "+q["commit"]+" 的唯一首次资格已通过。原 16 个故障/成功案例均保留，实际 56 次虚拟算子意图、46 次观察到的返回、43 份完整返回原件和 33 次检查通过记录逐项一致。\n\n实际 Torch 导入、真实模型、HIA、原 72 次模型回放均为 0。夹具提取被冻结 CAPTURE 的同一回调和 head 返回代码，不加载原模型。\n\n已保存 NaN 原位字、坏形状/坏 dtype 返回、错误顺序、算子抛错、转换失败、短写成功和两字节部分写失败。三个未完整保全的返回如实保持 incomplete，未把计算失败或保全失败当作接受。\n\n独立读回核验原 ZIP 全 310 成员的 CRC、逐 SHA、嵌套清单及磁盘字节，并从所有 16 个 CASE.before_assert 原件逐条核验 46 个返回的完整字或明确部分前缀；没有重跑任何资格。\n\n外层实际耗时 "+repr(receipt["total_wall_seconds"])+" 秒；这次短运行不是一般硬实时保证。父文件 I/O、调度、硬杀与不可用存储仍有已声明边界。65,536 字节是 capture 后入档准入上限，不是任意 Tensor 转换的峰值内存界。\n\n原 CAPTURE 成功 72 次模型证据没有重放或改写。本片关闭已审实现的返回后验证前保全缺口，只资格化固定纯故障合同；未执行实际模型 capture，也未宣称生产故障覆盖或模型收益。\n\n完整原档："+str(archive)+"\nSHA256："+q["original_archive"]["sha256"]+"\n"
 publish("RESULTS_ZH.md",report.encode())
 publish("READBACK_SOURCE.py",Path(__file__).read_bytes())
 manifest={p.name:identity(p.read_bytes()) for p in sorted(public.iterdir()) if p.is_file()}
 save("PUBLICATION_FILES.json",{"files":manifest,"proposed_git_base":"research/wsp_continuation_20261225_3b67/act2_return_retention_20261225/results/first_qualification_v1","source_commit":q["commit"]})
 groups=[];current=[]
 def group_bytes(items):return raw_json({"schema":"hepta.git-text-payload.v1","files":items})
 for name,pin in manifest.items():
  raw=(public/name).read_bytes();need(len(raw)<512000,"Git single-file size")
  item={"path":"research/wsp_continuation_20261225_3b67/act2_return_retention_20261225/results/first_qualification_v1/"+name,"content":raw.decode(),"bytes":len(raw),"sha256":pin["sha256"]}
  if current and len(group_bytes(current+[item]))>100000:groups.append(current);current=[]
  need(len(group_bytes([item]))<=100000,"single publication text group")
  current.append(item)
 if current:groups.append(current)
 pins=[]
 for i,items in enumerate(groups,1):
  name="PUBLICATION_GROUP"+str(i)+".json";raw=group_bytes(items);put(out/name,raw);pins.append({"path":str(out/name),**identity(raw)})
 prefix_files={str(p.relative_to(out)):identity(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}
 save("FILE_MANIFEST.json",{"files":prefix_files})
 bundle=out.with_suffix(".public.zip")
 with zipfile.ZipFile(bundle,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in sorted(out.rglob("*")):
   if p.is_file():z.write(p,str(p.relative_to(out)))
 with zipfile.ZipFile(bundle) as z:
  need(z.testzip() is None and set(z.namelist())==set(prefix_files)|{"FILE_MANIFEST.json"},"complete public bundle")
  for name,pin in prefix_files.items():need(identity(z.read(name))==pin,"public bundle exact bytes")
 handoff={"schema":"hepta.act2-return-prefix.public-handoff.v1","passed":True,"source_commit":q["commit"],"job_id":q["job_id"],"original_archive":{"path":str(archive),**q["original_archive"]},"science_manifest":identity(blobs["science/FILE_MANIFEST.json"]),"result":identity(blobs["science/data/RESULT.json"]),"readonly_check":identity((public/"READONLY_ARCHIVE_CHECK.json").read_bytes()),"public_files":len(manifest),"publication_groups":pins,"public_archive":{"path":str(bundle),**identity(bundle.read_bytes()),"payloads":len(prefix_files)},"scope":"Pure 16-case qualification plus readonly archive check; no repeated science."}
 save("FINAL_HANDOFF.json",handoff)
 print(json.dumps(handoff,sort_keys=True))
except BaseException as error:
 try:save("READBACK_FAILURE.json",{"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"new_scientific_operations":0})
 except BaseException:pass
 raise
