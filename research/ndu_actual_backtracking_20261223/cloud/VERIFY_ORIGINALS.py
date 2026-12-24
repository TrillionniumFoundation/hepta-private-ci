"""Complete byte/source/native gate; no scientific imports or numerical replay."""
import argparse,ast,base64,hashlib,io,json,os,re,stat,sys,traceback,zipfile,zlib
from pathlib import Path
CAP=96<<20
PARTS=tuple("actual_backtrack_results.part%02d"%i for i in range(1,25))
USER=PARTS+("actual_backtrack_artifact_index.json","actual_backtrack_execution_status.json")
AUTO=("hepta-input-attestation.json","hepta-process-resources.json")
NAMES=set(USER+AUTO+("stdout","stderr"))
PROFILE={"name":"private-cpu-process-600-as16g-v1","wall_seconds":600,
 "cpu_soft_seconds":550,"cpu_hard_seconds":560,"address_space_bytes":16<<30,
 "file_bytes":4<<20,"nofile":64,"core_bytes":0,"nice":15,"affinity_count":1,
 "scope":"scientific-child-process","cgroup_enforced":False,
 "aggregate_memory_or_CPU_quota_claimed":False}
def need(ok,why):
 if not ok:raise ValueError(why)
def ident(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def json_words(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def parse(raw):
 def pairs(rows):
  d={}
  for k,v in rows:
   need(k not in d,"Duplicate JSON key");d[k]=v
  return d
 def bad(x):raise ValueError("Nonfinite JSON token")
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def safe_name(n):
 need(type(n)is str and n and str(Path(n))==n and not Path(n).is_absolute()
      and ".." not in Path(n).parts
      and all(re.fullmatch(r"[A-Za-z0-9_.-]+",x) for x in Path(n).parts),"Canonical relative name")
 return n
def stamp(s):return tuple(getattr(s,n) for n in (
 "st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))
def read(path,cap=CAP):
 p=Path(path)
 need(not any(x.is_symlink() for x in (p,*p.parents)),"No source symlinks")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno())
  need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"Bounded regular original")
  raw=f.read(cap+1);b=os.fstat(f.fileno())
 need(len(raw)==a.st_size and stamp(a)==stamp(b)==stamp(p.lstat()),"Stable original bytes")
 return raw
def pinned(d,cap=CAP):
 need(type(d)is dict and set(d)=={"path","bytes","sha256"} and type(d["bytes"])is int
      and 0<=d["bytes"]<=cap and re.fullmatch("[a-f0-9]{64}",d["sha256"]),"External exact descriptor")
 raw=read(d["path"],cap);need(ident(raw)=={k:d[k] for k in ("bytes","sha256")},"External original SHA")
 return raw
def put(path,raw):
 need(not any(p.is_symlink() for p in (path,*path.parents)),"No destination symlink")
 path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:
  need(f.write(raw)==len(raw),"Complete durable write");f.flush();os.fsync(f.fileno())
 need(read(path,max(CAP,len(raw)))==raw,"Durable original readback")
def load_payload(entry,sm,cfg):
 vals={}
 for n in ast.parse(entry).body:
  if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
   key=n.targets[0].id
   if key in ("PAYLOAD_B64","PAYLOAD_SHA256"):
    need(key not in vals,"Unique envelope literal");vals[key]=ast.literal_eval(n.value)
 need(set(vals)=={"PAYLOAD_B64","PAYLOAD_SHA256"},"Complete envelope literals")
 decoder=zlib.decompressobj()
 raw=decoder.decompress(base64.b64decode(vals["PAYLOAD_B64"],validate=True),(768<<10)+1)
 need(len(raw)<=768<<10 and decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data
      and ident(raw)["sha256"]==vals["PAYLOAD_SHA256"],"Exact bounded envelope")
 payload=parse(raw)
 need(payload["schema"]=="actual-backtrack-source-envelope-v1" and payload["configuration"]==cfg,"Envelope configuration")
 sources={}
 for row in payload["files"]:
  n=safe_name(row["name"]);b=row["text"].encode()
  need(n not in sources and ident(b)=={k:row[k] for k in ("bytes","sha256")},"Envelope original source")
  sources[n]=b
 expected={n:{k:d[k] for k in ("bytes","sha256")} for n,d in sm["files"].items()}
 need({n:ident(b) for n,b in sources.items()}==expected,"Whole frozen embedded closure")
 template=sources["execution/ENTRY_TEMPLATE.py"]
 for t in (b"__PAYLOAD_B64__",b"__PAYLOAD_SHA256__"):need(template.count(t)==1,"Template literal count")
 rebuilt=template.replace(b"__PAYLOAD_B64__",vals["PAYLOAD_B64"].encode())
 rebuilt=rebuilt.replace(b"__PAYLOAD_SHA256__",vals["PAYLOAD_SHA256"].encode())
 need(rebuilt==entry,"Complete ENTRY equals frozen template plus literals")
 return sources,vals["PAYLOAD_SHA256"]

def unpack(raw,descriptor,cfg):
 need(ident(raw)==descriptor["archive"] and len(raw)<=cfg["archive_byte_cap"],"Whole unchanged ZIP")
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  info=z.infolist();names=[x.filename for x in info]
  need(not z.comment and len(names)==len(set(names))==descriptor["members"]
       and len(names)<=cfg["complete_file_cap"],"Complete unique archive namespace")
  need(all(not x.is_dir() and not x.flag_bits&1 and x.create_system==3
       and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG)
       and (x.external_attr>>16)&0o777==0o600 and x.compress_type==zipfile.ZIP_DEFLATED
       and 0<=x.file_size<=4<<20 for x in info),"Bounded regular archive originals")
  for n in names:safe_name(n)
  need(sum(x.file_size for x in info)<=cfg["complete_raw_cap"] and z.testzip() is None,"Expansion/CRC")
  files={n:z.read(n) for n in names}
 mf=parse(files["FILE_MANIFEST.json"])
 need(mf["schema"]=="stateful-joint-complete-original-files-v1"
      and set(mf["files"])==set(files)-{"FILE_MANIFEST.json"},"Exact complete manifest")
 need(all(ident(files[n])==d for n,d in mf["files"].items()),"Every original member SHA")
 need(sum(map(len,files.values()))==descriptor["raw_bytes"],"Complete raw byte accounting")
 return files

def main(P,D):
 need(P["schema"]=="actual-backtrack-original-collection-request-v1","New collection request schema")
 meta={k:pinned(P[k]) for k in ("entry","configuration","source_manifest","private_manifest","build_receipt",
                               "execute_stdout","execute_stderr","native_status_stdout","native_status_stderr")}
 cfg=parse(meta["configuration"]);sm=parse(meta["source_manifest"]);build=parse(meta["build_receipt"])
 need(cfg["schema"]=="actual-backtrack-single-execution-v1" and cfg["request_id"]==P["request_id"]
      and cfg["process_profile"]==PROFILE and cfg["declared_artifacts"]==list(USER),"Exact fixed configuration")
 source_sha=ident(meta["entry"])["sha256"]
 for k,b in (("entry",meta["entry"]),("configuration",meta["configuration"]),
             ("source_manifest",meta["source_manifest"]),("private_manifest",meta["private_manifest"])):
  need({n:build[k][n] for n in ("bytes","sha256")}==ident(b),"Original build binding "+k)
 need(build["candidate_imports"]==build["scientific_executions"]==build["provider_operations"]==0
      and build["source_before"]==build["source_after"],"Source-only immutable build record")
 sources,payload_sha=load_payload(meta["entry"],sm,cfg)
 need(set(cfg["inputs"])=={"before.words","gradient_recursive.words","backtrack_metadata.private.zip"}
      and cfg["inputs"]["before.words"]["bytes"]==3309076
      and cfg["inputs"]["gradient_recursive.words"]["bytes"]==3301204
      and all(0<d["bytes"]<=4<<20 for d in cfg["inputs"].values())
      and sum(d["bytes"] for d in cfg["inputs"].values())<=8<<20,
      "New exact three-input private boundary")
 need(len(cfg["science_file_caps"])==1890 and sum(cfg["science_file_caps"].values())==87850236
      and cfg["science_raw_cap"]==96<<20 and cfg["complete_raw_cap"]==128<<20,
      "New bounded complete actual-only scientific namespace")
 need({n:sm["entry"][n] for n in ("bytes","sha256")}==ident(meta["entry"]),"Manifest complete ENTRY identity")
 E=parse(meta["execute_stdout"])["result"];N=parse(meta["native_status_stdout"]);C=N["cloud_receipt"]
 need(E["request_id"]==P["request_id"] and E["adapter_job_id"]==N["job_id"]==C["job_id"],"Owned request/job")
 need(N["code_sha256"]==E["intent"]["source_sha256"]==source_sha,"Exact scientific source")
 need(type(N["submit_attempts"])is int and N["submit_attempts"]==1
      and type(C["exit_code"])is int and N["state"]==C["state"],"Unique stopped terminal")
 need((C["state"]=="succeeded" and C["exit_code"]==0)
      or (C["state"] in ("failed","cancelled") and C["exit_code"]!=0),"Terminal/exit agreement")
 need(C["cloud_execution_stopped"] is True and C["cloud_process_group_alive"] is False,"Execution stopped")
 need(E["receipts"]["bind"]["owned_runtime"] is True
      and E["receipts"]["bind"]["owned_kernel"] is True,"Task-owned runtime and kernel")
 binding={k:N[k] for k in ("job_id","payload_sha256","endpoint","kernel_id","session_id")}
 for k,v in binding.items():
  need(C[k]==v,"Native terminal identity")
  if k!="job_id":need(E["receipts"]["observation"][k]==v,"Original observed identity")
 resource={"schema":"hepta-colab-resource-private-v1","name":cfg["profile"],
  "limits":{"max_wall_seconds":600,"max_artifact_bytes":CAP,"max_output_bytes":8<<20,"max_work_file_bytes":4<<20}}
 resource["sha256"]=hashlib.sha256(json.dumps(resource,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
 need(N["resource_contract"]==resource,"Exact installed resource contract")
 need(set(P["originals"])==set(N["artifacts"])==NAMES and len(NAMES)==30,"All30 original files")
 originals={}
 for n,d in P["originals"].items():
  b=pinned(d,(8<<20) if n in ("stdout","stderr") else (4<<20));row=N["artifacts"][n]
  need(ident(b)=={"bytes":row["size"],"sha256":row["sha256"]},"Native original size/SHA "+n)
  need(E["artifact_manifest"][n]=={"size":row["size"],"sha256":row["sha256"]},"Execute/native manifest "+n)
  originals[n]=b
 need(sum(map(len,originals.values()))<=CAP,"Actual whole30 original total cap")
 private=parse(meta["private_manifest"])
 need(ident(meta["private_manifest"])==cfg["private_manifest"]
      and private["owning_task"]==P["request_id"]
      and E["intent"]["private_input_manifest_sha256"]==cfg["private_manifest"]["sha256"],"Private owner/declaration")
 att=parse(originals[AUTO[0]]);rr=parse(originals[AUTO[1]])
 need(att["schema"]=="hepta-colab-private-input-attestation-cpu600-v1"
      and att["manifest_sha256"]==cfg["private_manifest"]["sha256"]
      and att["files"]==[{"name":n,**d} for n,d in cfg["inputs"].items()]
      and att["total_bytes"]==sum(d["bytes"] for d in cfg["inputs"].values()),"All three complete declared inputs")
 need(att["router_binding"]=={"task_id":P["request_id"],"intent_sha256":E["digest"],
      "account_identity_sha256":E["account_identity_sha256"]}
      and att["all_file_bytes_verified_before_child"] is True
      and att["all_file_bytes_unchanged_after_child"] is True,"Original input after attestation")
 for k,v in binding.items():need(att[k]==v,"Input native identity")
 need(rr["schema"]=="hepta-colab-private-process-resource-cpu600-v1" and rr["profile"]==PROFILE
      and rr["identity"]==binding and rr["code_sha256"]==source_sha
      and rr["cgroup_enforced"] is False and rr["source_imports_before_limits"] is False,"Actual resource attestation")
 for k,maxima in {"CPU":(550,560),"AS":(16<<30,16<<30),"FSIZE":(4<<20,4<<20),"NOFILE":(64,64),"CORE":(0,0)}.items():
  v=rr["actual_rlimits"][k]
  need(len(v)==2 and all(type(x)is int and 0<=x<=m for x,m in zip(v,maxima)),"Native process limit")
 need(len(rr["affinity"])==1 and type(rr["affinity"][0])is int and rr["affinity"][0]>=0
      and type(rr["nice"])is int and rr["nice"]>=15,"Native CPU/nice contract")
 status=parse(originals["actual_backtrack_execution_status.json"])
 desc=parse(originals["actual_backtrack_artifact_index.json"])
 need(status["schema"]=="actual-backtrack-complete-execution-v1" and status["archive"]==desc
      and status["payload_sha256"]==payload_sha and status["complete_archive"] is True
      and status["source_and_inputs_unchanged"] is True and status["hold_runtime"] is False,"Complete preserved non-HOLD envelope")
 need(status["passed"] is (C["exit_code"]==0),"Scientific/native exit agreement")
 need(desc["schema"]=="stateful-joint-complete-archive-v1"
      and desc["all_original_files_retained"] is True and desc["crc_and_each_member_sha_verified"] is True
      and desc["parts"]==[{"name":n,**ident(originals[n])} for n in PARTS],"Fixed24 complete original parts")
 archive=b"".join(originals[n] for n in PARTS);files=unpack(archive,desc,cfg)

 expected_sources={n:ident(b) for n,b in sources.items()};expected_sources["ENTRY.py"]=ident(meta["entry"])
 all_expected={**expected_sources,**{"input/"+n:d for n,d in cfg["inputs"].items()}}
 need(files["provenance/CONFIGURATION.json"]==meta["configuration"],"Original full configuration bytes")
 for phase in ("BEFORE","AFTER"):
  row=parse(files["provenance/IDENTITIES_"+phase+".json"])
  need(row=={"expected":all_expected,"observed":all_expected,"changed_originals":{},"equal":True,"errors":[]},
       "Every source/input before and after identity")
 for n,d in all_expected.items():need(ident(files["provenance/originals/"+n])==d,"Full original source/input snapshot")
 binding=parse(sources["backtrack/SOURCE_BINDINGS.json"])
 raw_inputs={n:files["provenance/originals/input/"+n] for n in cfg["inputs"]}
 for n in ("before.words","gradient_recursive.words"):
  need(ident(raw_inputs[n])==binding["selected_archive_members"]["science/train/parameters/"+n],
       "Complete original before/recursive-gradient bytes")
 with zipfile.ZipFile(io.BytesIO(raw_inputs["backtrack_metadata.private.zip"])) as z:
  zi=z.infolist();zn=z.namelist()
  need(len(zn)==len(set(zn))==18 and set(zn)==set(cfg["metadata_members"])
       and not z.comment and all(not i.is_dir() and not i.flag_bits&1
       and i.compress_type==zipfile.ZIP_STORED and 0<=i.file_size<=1<<20 for i in zi)
       and z.testzip() is None,"Complete unchanged metadata archive")
  retained_metadata={n:z.read(n) for n in zn}
 need({n:ident(b) for n,b in retained_metadata.items()}==cfg["metadata_members"],"Every retained original metadata byte")
 original_mf=retained_metadata["original/FILE_MANIFEST.json"]
 need(ident(original_mf)==binding["original_archive_manifest"],"Original science archive linkage")
 original_records=parse(original_mf)["files"]
 for new,old in cfg["archive_member_mapping"].items():
  need(ident(retained_metadata[new])==original_records[old]
       ==binding["selected_archive_members"][old],"Every original score/layout/environment/proposal")
 need(ident(retained_metadata["stateful_train_inputs.private.zip"])==binding["original_prepared_inputs"],
      "Complete old encoder feature/target bundle, without semantic access")
 for key,name in (("terminal","AUDIT_TERMINAL.json"),("byte_gate","AUDIT_BYTE_GATE.json"),("parameter_audit","PARAMETER_AUDIT.json")):
  need(ident(retained_metadata["original/"+name])==binding["independent_reader"][key],"Whole prior reader evidence")
 need(parse(files["provenance/NATIVE_INPUT_ATTESTATION_BEFORE.original.json"])
      ==dict(att,all_file_bytes_unchanged_after_child=None),"Before original attestation")
 need(files["provenance/NATIVE_RESOURCE_ATTESTATION.original.json"]==originals[AUTO[1]],"Resource receipt original bytes")
 env=parse(files["provenance/ENVIRONMENT_BEFORE.json"])
 need(env==parse(files["provenance/ENVIRONMENT_AFTER.json"]) and env["python_version"]=="3.13.18"
      and env["torch_threads"]==env["torch_interop_threads"]==1,"Same admitted process environment")
 for n,v in {"numpy":"2.4.6","scipy":"1.16.3","mpmath":"1.3.0","torch":"2.14.1+cpu"}.items():
  need(env["packages"][n]["actual"]==env["packages"][n]["metadata"]==v,"Actual package version")
 need(parse(retained_metadata["original/ENVIRONMENT_BEFORE.json"])==cfg["original_environment"]
      ==binding["original_environment"],"Exact original numerical environment")
 for phase in ("BEFORE","AFTER"):
  comparison=parse(files["provenance/ENVIRONMENT_COMPARISON_"+phase+".json"])
  need(comparison["schema"]=="actual-backtrack-environment-comparison-v1"
       and comparison["original"]==cfg["original_environment"] and comparison["current"]==env
       and comparison["critical_numerical_interfaces_equal"] is True
       and comparison["full_compiled_library_or_hardware_identity_claimed"] is False,
       "New environment comparison against exact original")
  for key in ("python","python_version","torch_threads","torch_interop_threads"):
   need(env[key]==cfg["original_environment"][key],"Original Python/thread interface")
  for name in ("numpy","scipy","mpmath","torch"):
   for key in ("actual","metadata","bytes","sha256"):
    need(env["packages"][name][key]==cfg["original_environment"]["packages"][name][key],
         "Original package version/init-byte numerical interface")
 terminal=parse(files["provenance/SCIENTIFIC_TERMINAL.json"])
 need(terminal["started"] is status["scientific_started"] and terminal["completed"] is status["scientific_completed"]
      and terminal["identity_ok"] is True and terminal["scientific_retries"]==status["scientific_retries"]==0
      and terminal["errors"]==status["errors"],"Full scientific terminal and error history")
 prefix=parse(files["provenance/SCIENTIFIC_PREFIX_INDEX.json"])
 science={n.removeprefix("science/"):ident(b) for n,b in files.items() if n.startswith("science/")}
 need(prefix["files"]==science and prefix["raw_bytes"]==sum(d["bytes"] for d in science.values())
      and set(science)<=set(cfg["science_file_caps"]),"Every saved scientific prefix byte")
 for n,d in science.items():need(d["bytes"]<=cfg["science_file_caps"][n],"Fixed scientific record cap")
 standard={"LAUNCH_INTENT.json","PROCESS_USAGE_BEFORE.json","CONFIGURATION.json",
 "NATIVE_INPUT_ATTESTATION_BEFORE.original.json","NATIVE_RESOURCE_ATTESTATION.original.json","DISK_ADMISSION.json",
 "IDENTITIES_BEFORE.json","IDENTITIES_AFTER.json","ENVIRONMENT_BEFORE.json","ENVIRONMENT_AFTER.json",
 "ENVIRONMENT_COMPARISON_BEFORE.json","ENVIRONMENT_COMPARISON_AFTER.json",
 "science_stdout.original.txt","science_stderr.original.txt","SCIENTIFIC_PROGRESS.json",
 "SCIENTIFIC_PREFIX_INDEX.json","PROCESS_USAGE_AFTER.json","SCIENTIFIC_TERMINAL.json"}
 optional={"SCIENTIFIC_RETURN.json","SCIENTIFIC_EXCEPTION.original.json"}
 have={n.removeprefix("provenance/") for n in files if n.startswith("provenance/") and not n.startswith("provenance/originals/")}
 need(standard<=have and have<=standard|optional,"Complete explicit provenance success/failure namespace")
 allowed={"FILE_MANIFEST.json"}|{"science/"+n for n in science}|{"provenance/"+n for n in have}|{"provenance/originals/"+n for n in all_expected}
 need(set(files)==allowed,"No unaccounted complete archive originals")
 if status["passed"]:
  need(status["scientific_started"] is True and status["scientific_completed"] is True
       and not status["errors"] and prefix["complete"] is True
       and set(science)==set(cfg["science_file_caps"]) and len(science)==1890,
       "Complete successful scientific namespace")
  result=parse(files["provenance/SCIENTIFIC_RETURN.json"])
  need(result==parse(files["science/integration/SUMMARY.json"]),"Exact integration return original")
  for k,v in cfg["required_result"].items():need(type(result[k])is type(v) and result[k]==v,"Frozen successful return")
  need("SCIENTIFIC_EXCEPTION.original.json" not in have,"No suppressed successful exception")
  word_names={"candidates/"+label+"/parameters.words" for label in ("step_1_32","step_1_128","step_1_512")}
  need({n for n in science if n.endswith(".words")}==word_names
       and all(science[n]["bytes"]==3309076 for n in word_names)
       and sum(science[n]["bytes"] for n in word_names)==9927228,
       "All three complete original candidate checkpoints")
  selection=parse(files["science/SELECTION.json"])
  need(selection["all_three_completed"] is True
       and selection["fixed_candidate_order"]==["step_1_32","step_1_128","step_1_512"]
       and selection["selected_label"] in ("before","step_1_32","step_1_128","step_1_512")
       and selection["selection_status"]=="pending_external_native_exit_and_complete_original_retention"
       and selection["checkpoint_deployed_or_original_overwritten"] is False,
       "All candidates recorded; producer selection still awaits this external byte gate")
 else:
  need("SCIENTIFIC_EXCEPTION.original.json" in have and status["errors"],"Complete failure cause")
 copies={}
 for label in ("precollect","retention_mirror"):
  dest=D/label;dest.mkdir(mode=0o700);copied={}
  for n,b in originals.items():put(dest/n,b);copied[n]=ident(read(dest/n))
  for n,b in meta.items():put(dest/(n+".original"),b)
  joined=b"".join(read(dest/n) for n in PARTS)
  retained=unpack(joined,desc,cfg)
  need({n:ident(b) for n,b in retained.items()}=={n:ident(b) for n,b in files.items()},"Durable copy member SHA")
  put(dest/"actual_backtrack_results.original.zip",joined)
  copies[label]={"originals":copied,"archive":ident(read(dest/"actual_backtrack_results.original.zip"))}
  need({p.name for p in dest.iterdir()}==set(originals)|{n+".original" for n in meta}
       |{"actual_backtrack_results.original.zip"},"Exact durable copy namespace")
  fd=os.open(dest,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
 need(copies["precollect"]==copies["retention_mirror"],"Two complete durable copies")
 report={"schema":"actual-backtrack-complete-original-collection-gate-v1","passed":True,
  "request_id":P["request_id"],"native_state":C["state"],"hold_runtime":False,
  "scientific_passed":status["passed"],"scientific_modules_imported":False,"science_replayed":False,
  "native_scientific_exit":C["exit_code"],"native_submit_attempts":1,"native_stopped":True,
  "original_files":30,"total_original_bytes":sum(map(len,originals.values())),
  "archive":desc["archive"],"members":len(files),"raw_bytes":sum(map(len,files.values())),
  "scientific_original_files":len(science),"source_files":len(expected_sources),
  "all_namespace_CRC_member_SHA_checked":True,"both_native_input_attestations_verified":True,
  "source_input_unchanged":True,"two_durable_copies_verified":True,
  "durable_copies":copies,"same_host_not_independent_failure_domains":True,
  "original_metadata_identities":{n:ident(b) for n,b in meta.items()},
  "collector_source":ident(read(__file__,1<<20)),
  "collection_request":ident(read(D/"COLLECTION_REQUEST.original.json",1<<20)),
  "configuration":ident(meta["configuration"]),"build_receipt":ident(meta["build_receipt"]),
  "source_manifest":ident(meta["source_manifest"]),"entry_sha256":source_sha,
  "numerical_scope":"Only complete originals and recorded producer status; independent numerical audit remains separate"}
 put(D/"COLLECTION_GATE.private.json",json_words(report))
 print(json.dumps(report,sort_keys=True))
 return report

if __name__=="__main__":
 os.umask(0o077)
 ap=argparse.ArgumentParser();ap.add_argument("--request",required=True);ap.add_argument("--request-sha256",required=True)
 args=ap.parse_args();raw=read(args.request,1<<20)
 need(ident(raw)["sha256"]==args.request_sha256,"Frozen collection request")
 P=parse(raw);D=Path(P["destination"])
 need(D.is_absolute() and not any(p.is_symlink() for p in (D,*D.parents)),"Private destination")
 allpaths=[Path(args.request),Path(__file__)]+[Path(P[k]["path"]) for k in
 ("entry","configuration","source_manifest","private_manifest","build_receipt","execute_stdout","execute_stderr",
  "native_status_stdout","native_status_stderr")]+[Path(d["path"]) for d in P["originals"].values()]
 need(all(not p.resolve().is_relative_to(D.resolve()) for p in allpaths),"Destination cannot contain an original input")
 D.mkdir(mode=0o700)
 put(D/"COLLECTION_REQUEST.original.json",raw);put(D/"VERIFY_ORIGINALS.py",read(__file__,1<<20))
 try:main(P,D)
 except BaseException:
  put(D/"COLLECTION_FAILURE.original.txt",traceback.format_exc().encode());raise
