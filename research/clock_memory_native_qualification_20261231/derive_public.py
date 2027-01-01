"""Derive public numerical bytes from an immutable archive; no actor imports."""
import argparse,base64,copy,hashlib,io,json,re
from pathlib import Path
import zipfile
ARCHIVE_SHA="57c802c8314e4aa7b7f0dd26bfb8fa106f550db32ef7063a1a8a4a14e27e9219"
PROTOCOL_SHA="e6fdbb46f7c682b6e00d39f5170b46446adace107866c4700b7e90fda5237d8a"
def identity(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def main(archive,output):
 archive=Path(archive);output=Path(output);blob=archive.read_bytes()
 assert len(blob)==3651617 and identity(blob)["sha256"]==ARCHIVE_SHA
 output.mkdir(parents=True,exist_ok=False)
 with zipfile.ZipFile(io.BytesIO(blob)) as z:
  manifest=json.loads(z.read("ARCHIVE_MANIFEST.json"))["files"]
  assert len(manifest)==2808 and set(z.namelist())==set(manifest)|{"ARCHIVE_MANIFEST.json"}
  original={}
  for name,expected in manifest.items():
   raw=z.read(name);assert identity(raw)==expected;original[name]=raw
 numerical={};provenance={}
 def take(destination,source):
  numerical[destination]=original[source]
  provenance[destination]=dict(original_member=source,original=identity(original[source]),transform="none")
 def derive(destination,source,value,removed):
  numerical[destination]=canonical(value)
  provenance[destination]=dict(original_member=source,original=identity(original[source]),transform="JSON field selection; numerical contents preserved",removed_fields=removed)
 for name in sorted(original):
  if name.startswith("p/source/"):take("source_snapshot/"+name.removeprefix("p/source/"),name)
  elif name.startswith("p/inputs/"):take("inputs/"+name.removeprefix("p/inputs/"),name)
 protocol=json.loads(original["p/PROTOCOL.json"])
 assert identity(original["p/PROTOCOL.json"])["sha256"]==PROTOCOL_SHA
 public_protocol=copy.deepcopy(protocol);removed=["execution."+k for k in ("home_relative","output_relative","temporary_relative")]
 for key in ("home_relative","output_relative","temporary_relative"):del public_protocol["execution"][key]
 public_protocol["original_protocol_sha256"]=PROTOCOL_SHA
 derive("PROTOCOL.public.json","p/PROTOCOL.json",public_protocol,removed)
 take("ORIGINAL_RESULT.json","r/RESULT.json");take("clock_memory.so","r/native/clock_memory.so")
 take("compile/RESULT.json","p/compile_preflight/RESULT.json")
 for directory in ("mechanical01","mechanical02"):
  for name in ("PRE_RUN.json","RESULT.json","stderr.txt","stdout.txt"):take(directory+"/"+name,directory+"/"+name)
 take("repair/INITIAL_CLOSED_STATE_REPRO.json","repair01/INITIAL_CLOSED_STATE_REPRO.json")
 for sequence in range(1,154):
  base="r/native/calls/"+format(sequence,"04d")+"/";dest="calls/"+format(sequence,"04d")+"/"
  for name in ("config.bin","query.bin","before.bin","returned_0.bin","returned_1.bin","returned_2.bin","COMPARISON.json"):take(dest+name,base+name)
  receipt=json.loads(original[base+"RECEIPT.json"])
  selected={k:receipt[k] for k in ("generation","status","termination_confirmed","values")}
  selected["artifact_sha256"]=receipt["artifact"]["sha256"]
  selected["buffers"]=[{k:item[k] for k in ("argument","kind","byte_length","sha256")} for item in receipt["buffers"]]
  selected["original_receipt_sha256"]=identity(original[base+"RECEIPT.json"])["sha256"]
  derive(dest+"RECEIPT.public.json",base+"RECEIPT.json",selected,["artifact.id","artifact.uri","buffers[*].artifact"])
  for name in ("INTENT.json","DONE.json"):
   record=json.loads(original[base+name]);del record["request_key"]
   derive(dest+name.replace(".json",".public.json"),base+name,record,["request_key"])
 measurement=json.loads(original["r/native/measurements.json"])
 keep=("schema","metric","baseline_value","candidate_value","improvement_ratio","measurement_scope","native_correctness_scope","native_runs","observations","outcome","planned_cases","planned_workload_complete","reference_runs","reference_wall_ns","universal_equivalence_or_native_refinement_proved")
 public_measurement={k:measurement[k] for k in keep}
 derive("build/measurements.public.json","r/native/measurements.json",public_measurement,sorted(set(measurement)-set(keep)))
 vm_count=0
 for role in ("baseline","candidate"):
  ref=measurement["reference_runs"][role];report=ref["report"]
  assert ref["started"] is True and ref["termination_confirmed"] is True and ref["returncode"]==0
  assert report["native_code_executed"] is False and report["complete"] is True
  assert report["completed_cases"]==report["planned_cases"]==len(report["observations"])==3
  assert report["warmup"]==0 and report["repetitions"]==1
  vm_count+=report["completed_cases"]
 assert vm_count==6
 accounting=dict(schema="hepta.clock-memory-native-accounting-clarification.v1",original_result=identity(original["r/RESULT.json"]),original_protocol_sha256=PROTOCOL_SHA,owned_native_calls=153,build_admission_native_calls=6,total_native_calls=159,additional_build_core_vm_executions=6,vm_native_code_executed=False,new_cpu_Memory_ingest_calls=0,new_independent_list_reference_transitions=0,new_natural_task_samples=0,new_calls_during_derivation=0,clarification="The frozen zero new_reference_transitions field denotes no new authored Memory.ingest or independent-list replay. Standard build admission did execute six Core VM cases; do not describe all reference execution as zero.",original_records_changed=False)
 numerical["ACCOUNTING.json"]=canonical(accounting)
 closed=json.loads(original["r/native/OWNER_CLOSED.json"]);del closed["owner"]
 derive("OWNER_CLOSED.public.json","r/native/OWNER_CLOSED.json",closed,["owner"])
 forbidden=(rb"/home/[^/\\s]+/",rb"hia://artifacts/[a-zA-Z0-9]+",rb"libfile_[a-zA-Z0-9_-]{16,}")
 for name,raw in numerical.items():
  if name.endswith((".json",".py",".md",".txt",".hepta")) and any(re.search(pattern,raw) for pattern in forbidden):raise ValueError("private locator remains in "+name)
 members={name:identity(raw) for name,raw in numerical.items()}
 evidence_manifest=dict(schema="hepta.clock-memory-public-numerical-evidence.v1",original_archive=dict(bytes=len(blob),sha256=ARCHIVE_SHA),original_protocol_sha256=PROTOCOL_SHA,members=members,provenance=provenance,omitted_original_classes=["private service SQLite and artifact namespace identifiers","private tool/job metadata and absolute locations","duplicate images/source copies and original opaque request/lease labels"],full_original_retained=True,additional_native_calls=0)
 numerical["PROVENANCE.json"]=canonical(evidence_manifest)
 research=output/"research/clock_memory_native_qualification_20261231";research.mkdir(parents=True)
 evidence=research/"NUMERICAL_EVIDENCE.zip"
 with zipfile.ZipFile(evidence,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,raw in sorted(numerical.items()):z.writestr(name,raw)
 with zipfile.ZipFile(evidence) as z:
  assert set(z.namelist())==set(members)|{"PROVENANCE.json"}
  for name,expected in members.items():assert identity(z.read(name))==expected
 for name,raw in original.items():
  if name.startswith("p/source/tools/hcsn/clock_memory_native_20261231/") or name.startswith("p/source/research/hcsn_clock_memory_native_20261231/"):
   dest=output/name.removeprefix("p/source/");dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
 (research/"RESULT.json").write_bytes(original["r/RESULT.json"])
 (research/"ACCOUNTING.json").write_bytes(canonical(accounting))
 (research/"PROTOCOL.public.json").write_bytes(numerical["PROTOCOL.public.json"])
 (research/"derive_public.py").write_bytes(Path(__file__).read_bytes())
 derivation=dict(schema="hepta.clock-memory-public-derivation.v1",original_archive=identity(blob),original_protocol=identity(original["p/PROTOCOL.json"]),original_result=identity(original["r/RESULT.json"]),public_evidence=identity(evidence.read_bytes()),public_numerical_members=len(numerical),exact_frozen_source_files=len(protocol["runtime_binding"]["source_manifest"]),removal_record="NUMERICAL_EVIDENCE.zip/PROVENANCE.json per-file removed fields",full_original_retained=True,new_native_calls=0,new_actor_calls=0)
 (research/"DERIVATION.json").write_bytes(canonical(derivation))
 summary="""# HCSN authored clock memory：原生有限资格

新 MCV1/MIV1/MSV1 内核完成 153 次 owned 调用：91 次正常更新全缓冲相等，62 次拒绝保留原始完整状态。五个固定组内，86 条后继调用实际使用上一条返回的状态字节。另有 6 次构建准入 native，native 总数为 159。

标准 HIA 构建准入还进行了 6 次非 native Core VM 解释执行，完整保留于 build/measurements.public.json，不能与 native 合并，也不能写成所有 reference 执行为零。未重新运行 CPU Memory.ingest 或独立列表参考，无自然任务样本、GPU 或生产模型采纳。

## 已验证的范围

S=2..33、C=1..8 的有限 ABI；本次为五个具体正常序列和 62 个拒例，不是整个参数域的穷举。i32 位表示、事件引用顺序、未用槽的规范零、u63 边界和连续时钟均纳入输入。完整 Gene/config/state 身份由 host 审核；内核只比较 opaque 标签，不认证外部事件。

最初 adapter 的 close 未 fence，被独立审查发现并以显式测试替身复现。原源码、13 项结果和复现保留；修后新增关闭前置拒绝测试，14 项机械检查通过。内核和原 153 个输入没有改变，旧 526/96 资格没有重标。

原生 entry 不实现 interpolation、resize、持久 Cell owner、任务效用或 theta 连续过程的充分性。运行时长含构建、进程、记录和持久 I/O，不是性能比较；同镜像 build baseline/candidate 的微小计时差不能算算法加速。

## 工件

NUMERICAL_EVIDENCE.zip 包含完整冻结运行源码快照、完整 Gene/输入/预期、所有实际返回缓冲、去私有命名空间后的回执、六 native 与六 Core VM 构建报告、机械与修复记录。PROVENANCE.json 逐项绑定原件 SHA 与删除字段。完整原始服务账本和工具元数据另保留，公开派生不把内容哈希当作执行授权。

复现应使用 ZIP 内 source_snapshot 的完整固定依赖；此发布没有回退公共主分支中的共享 CPU 文件。公开协议显式保留 original_protocol_sha256；其去私有路径的字节不冒充原始协议。
"""
 (research/"README_ZH.md").write_text(summary)
 public_files={str(p.relative_to(output)):identity(p.read_bytes()) for p in sorted(output.rglob("*")) if p.is_file()}
 (output/"PUBLIC_MANIFEST.json").write_bytes(canonical(public_files))
 packaged=output.parent/"HCSN_Clock_Memory_Native159_Public_Source_Evidence_20261231_56618.zip"
 with zipfile.ZipFile(packaged,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for p in sorted(output.rglob("*")):
   if p.is_file():z.write(p,str(p.relative_to(output)))
 delivery=dict(schema="hepta.public-clock-memory-delivery.v1",original_archive=identity(blob),public_zip=dict(name=packaged.name,**identity(packaged.read_bytes()),encoding="base64",content=base64.b64encode(packaged.read_bytes()).decode()),public_files=public_files,additional_native_calls=0)
 (output.parent/"PUBLIC_DELIVERY.json").write_bytes(canonical(delivery))
 print(json.dumps(dict(status="derived-and-member-verified",public_files=len(public_files),public_zip=identity(packaged.read_bytes()),public_zip_name=packaged.name,evidence_members=len(numerical),native_calls=159,additional_build_core_vm=6,new_calls=0)),flush=True)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("output")
 args=p.parse_args();main(args.archive,args.output)
