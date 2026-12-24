"""Byte/AST-only assembly for the frozen three-candidate actual backtracking run.

No candidate imports, tensors, gradients, encoders, provider discovery or submit.
The original archive is fully byte-pinned; selected original words and metadata
are copied, never numerically reconstructed by this builder.
"""
import argparse,ast,base64,hashlib,io,json,os,re,stat,zipfile,zlib
from pathlib import Path
REQUEST="hcsn-actual-backtrack-three-54bd-v1"
LABELS=("step_1_32","step_1_128","step_1_512")
PARTS=tuple("actual_backtrack_results.part%02d"%i for i in range(1,25))
USER=PARTS+("actual_backtrack_artifact_index.json","actual_backtrack_execution_status.json")
PROFILE={"name":"private-cpu-process-600-as16g-v1","wall_seconds":600,
 "cpu_soft_seconds":550,"cpu_hard_seconds":560,"address_space_bytes":16<<30,
 "file_bytes":4<<20,"nofile":64,"core_bytes":0,"nice":15,"affinity_count":1,
 "scope":"scientific-child-process","cgroup_enforced":False,"aggregate_memory_or_CPU_quota_claimed":False}
def need(ok,why):
 if not ok:raise ValueError(why)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def git_identity(raw):return dict(identity(raw),git_blob_sha1=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def parse(raw):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,"Duplicate JSON key");d[k]=v
  return d
 def bad(token):raise ValueError("Nonfinite JSON token "+token)
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def relative(n):
 need(type(n)is str and n and str(Path(n))==n and not Path(n).is_absolute()
      and ".." not in Path(n).parts and all(re.fullmatch(r"[A-Za-z0-9_.-]+",p) for p in Path(n).parts),"Canonical relative name")
 return Path(n)
def stamp(s):return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))
def read(p,cap=4<<20):
 p=Path(p);need(not any(x.is_symlink() for x in (p,*p.parents)),"No source symlinks")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"Bounded single-link regular source")
  raw=f.read(cap+1);b=os.fstat(f.fileno())
 need(len(raw)==a.st_size and stamp(a)==stamp(b)==stamp(p.lstat()),"Stable original byte read")
 return raw
def put(p,raw):
 p=Path(p);need(not any(x.is_symlink() for x in (p,*p.parents)),"No destination symlinks")
 p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:need(f.write(raw)==len(raw),"Full write");f.flush();os.fsync(f.fileno())
 need(read(p,max(4<<20,len(raw)))==raw,"Durable original readback")
def archive_words(files):
 sink=io.BytesIO()
 with zipfile.ZipFile(sink,"w",zipfile.ZIP_STORED,allowZip64=False) as z:
  for n,b in sorted(files.items()):
   relative(n);i=zipfile.ZipInfo(n,(1980,1,1,0,0,0));i.create_system=3;i.external_attr=(stat.S_IFREG|0o600)<<16
   z.writestr(i,b)
 raw=sink.getvalue()
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  need(set(z.namelist())==set(files) and len(z.namelist())==len(files) and z.testzip() is None,"Stored ZIP full namespace and CRC")
  need(all(z.read(n)==b for n,b in files.items()),"Every unchanged stored original")
 return raw
def science_caps():
 caps={};modes=list(range(4))
 for a in range(4):
  for _ in range(2):
   modes.append(a)
   for b in range(4):modes.extend((b,b))
 need(len(modes)==76 and all(modes.count(i)==19 for i in range(4)),"Fixed complete payload index order")
 for label in LABELS:
  p="candidates/"+label
  caps[p+"/parameters.words"]=3309076;caps[p+"/parameters.layout.json"]=16384
  caps[p+"/PROPOSAL.json"]=65536;caps[p+"/AGGREGATE.json"]=1<<20
  for context in range(8,16):
   q=p+"/context_%02d"%context
   for i,m in enumerate(modes):caps[q+"/payloads/%03d.%s"%(i,("txt","png","wav","avi")[m])]=(64,3172,32044,12616)[m]
   for n in ("GENERATION.json","SCORES.json"):caps[q+"/"+n]=1<<20
 caps.update({"baseline/AGGREGATE.json":1<<20,"integration/INPUT_ADMISSION.json":65536,
  "SELECTION.json":65536,"integration/POSTCHECK.json":65536,"integration/TIMINGS.json":65536,
  "integration/SUMMARY.json":1<<20})
 need(len(caps)==1890 and sum(caps.values())==87850236,"Prospective full scientific namespace and cap sum")
 return caps
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--locations",required=True);ap.add_argument("--locations-sha256",required=True)
 ap.add_argument("--output",required=True);ap.add_argument("--request-id",required=True)
 a=ap.parse_args();os.umask(0o077);need(a.request_id==REQUEST,"Unique frozen request ID")
 location_raw=read(a.locations);need(identity(location_raw)["sha256"]==a.locations_sha256,"External location pin")
 location=parse(location_raw);out=Path(a.output)
 need(out.is_absolute() and not any(p.is_symlink() for p in (out,*out.parents)),"Absolute private create-only output")
 roots=[Path(location[k]).resolve() for k in ("old_source_root","science_root","transport_root")]
 roots.extend(Path(location[k]["path"]).resolve() for k in ("original_archive","prepared_inputs"))
 need(all(not (out.resolve()==p or out.resolve().is_relative_to(p) or p.is_relative_to(out.resolve())) for p in roots),"No output overlap with original sources/inputs")
 out.mkdir(mode=0o700);observed={};files={}
 def original(path,descriptor,cap=4<<20):
  raw=read(path,cap);d={k:descriptor[k] for k in ("bytes","sha256")}
  need(identity(raw)==d,"Pinned original differs: "+str(path));observed[str(Path(path))]=d
  return raw
 def add(n,b):
  relative(n);need(n not in files and n!="ENTRY.py" and not n.startswith("input/"),"Unique source closure namespace")
  if n.endswith(".py"):ast.parse(b,filename=n)
  elif n.endswith(".json"):parse(b)
  files[n]=b
 science_root=Path(location["science_root"]);transport_root=Path(location["transport_root"])
 science_manifest_raw=original(science_root/"SOURCE_MANIFEST.json",location["science_manifest"])
 science_manifest=parse(science_manifest_raw)
 need(science_manifest["candidate_imports"]==science_manifest["new_model_calls"]==science_manifest["provider_calls"]==0,"Scientific source-only manifest")
 for n,d in science_manifest["files"].items():add("backtrack/"+n,original(science_root/relative(n),d))
 add("backtrack/SOURCE_MANIFEST.json",science_manifest_raw)
 binding=parse(files["backtrack/SOURCE_BINDINGS.json"]);protocol=parse(files["backtrack/PROTOCOL.json"])
 old_manifest_raw=original(Path(location["old_source_manifest"]["path"]),location["old_source_manifest"])
 need(identity(old_manifest_raw)==binding["old_executed_source_manifest"],"Exact old executed source closure")
 old_manifest=parse(old_manifest_raw)
 for n,d in binding["old_source_files"].items():
  need({k:old_manifest["files"][n][k] for k in ("bytes","sha256")}==d,"Frozen original source lineage")
  add(n,original(Path(location["old_source_root"])/relative(n),d))
 add("lineage/OLD_EXECUTED_SOURCE_MANIFEST.json",old_manifest_raw)
 transport_manifest_raw=original(transport_root/"SOURCE_MANIFEST.json",location["transport_manifest"])
 transport_manifest=parse(transport_manifest_raw)
 for n,d in transport_manifest["files"].items():add("execution/"+n,original(transport_root/relative(n),d))
 add("lineage/TRANSPORT_SOURCE_MANIFEST.json",transport_manifest_raw)
 need(1<=len(files)<=96,"Bounded complete embedded source closure")
 # Only byte extraction from the fully SHA-pinned previous archive; no scientific replay.
 archive_raw=original(Path(location["original_archive"]["path"]),location["original_archive"],100<<20)
 need(identity(archive_raw)=={k:binding["original_scientific_archive"][k] for k in ("bytes","sha256")},"Whole original archive linkage")
 selected={};metadata={};mapping={}
 with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
  infos=z.infolist();names=z.namelist()
  need(len(names)==len(set(names))==binding["original_scientific_archive"]["members"]
       and sum(i.file_size for i in infos)==binding["original_scientific_archive"]["raw_bytes"],"Pinned complete original archive namespace and expansion")
  manifest_raw=z.read("FILE_MANIFEST.json");need(identity(manifest_raw)==binding["original_archive_manifest"],"Original archive manifest")
  mf=parse(manifest_raw);metadata["original/FILE_MANIFEST.json"]=manifest_raw
  for n,d in binding["selected_archive_members"].items():
   need(mf["files"][n]==d and 0<=z.getinfo(n).file_size<=4<<20,"Selected original manifest linkage")
   b=z.read(n);need(identity(b)==d,"Every selected original word/metadata member");selected[n]=b
 del archive_raw
 input_words={n:selected["science/train/parameters/"+n] for n in ("before.words","gradient_recursive.words")}
 for n in ("before.layout.json","gradient_recursive.layout.json"):
  mapping[n]="science/train/parameters/"+n
 for context in range(8,16):mapping["baseline/context_%02d/SCORES.json"%context]="science/actual/before/context_%02d/SCORES.json"%context
 mapping["original/PROPOSAL.json"]="science/train/PROPOSAL.json"
 mapping["original/ENVIRONMENT_BEFORE.json"]="provenance/ENVIRONMENT_BEFORE.json"
 metadata.update({n:selected[old] for n,old in mapping.items()})
 prepared=original(Path(location["prepared_inputs"]["path"]),location["prepared_inputs"])
 need(identity(prepared)==binding["original_prepared_inputs"],"Whole original saved embedding/target bundle")
 metadata["stateful_train_inputs.private.zip"]=prepared
 audit_names={"terminal":"AUDIT_TERMINAL.json","byte_gate":"AUDIT_BYTE_GATE.json","parameter_audit":"PARAMETER_AUDIT.json"}
 for key,n in audit_names.items():
  d=location["independent_reader"][key]
  b=original(Path(d["path"]),d);need(identity(b)==binding["independent_reader"][key],"Original independent saved-byte audit binding")
  metadata["original/"+n]=b
 need(parse(metadata["original/ENVIRONMENT_BEFORE.json"])==binding["original_environment"],"Original environment bytes match public frozen binding")
 terminal=parse(metadata["original/AUDIT_TERMINAL.json"])
 need(terminal["passed"] is True and terminal["error_count"]==0 and terminal["model_or_gradient_replayed"] is False,"Prior saved-byte audit completed")
 metadata["METADATA_MANIFEST.json"]=encoded({"schema":"actual-backtrack-metadata-input-v1","scientific_calls":0,
  "original_archive":binding["original_scientific_archive"],"original_archive_manifest":binding["original_archive_manifest"],
  "archive_member_mapping":mapping,"files":{n:identity(b) for n,b in sorted(metadata.items())},
  "complete_before":identity(input_words["before.words"]),"complete_original_recursive_gradient":identity(input_words["gradient_recursive.words"]),
  "baseline_forward_replayed":False,"gradient_recomputed":False,"target_payloads_semantically_read":False})
 need(len(metadata)==18 and all(len(b)<=1<<20 for b in metadata.values()),"Compact exact metadata namespace")
 input_words["backtrack_metadata.private.zip"]=archive_words(metadata)
 need(all(0<len(b)<=4<<20 for b in input_words.values()) and sum(map(len,input_words.values()))<=8<<20,"Complete three-file private input bounds")
 # Canonical name order matches the installed native attestation order.
 input_words=dict(sorted(input_words.items()));inputs={n:identity(b) for n,b in input_words.items()}
 declarations=[]
 for n,b in input_words.items():
  p=out/"inputs"/n;put(p,b);declarations.append({"name":n,"path":str(p),**identity(b)})
 private={"schema":"hepta-private-input-manifest-v1","owning_task":REQUEST,"is_private":True,
  "license_name":"CC-BY-NC-4.0","total_bytes":sum(map(len,input_words.values())),"files":declarations}
 private_raw=encoded(private);need(len(private_raw)<=128<<10,"Installed private manifest bound")
 native_input=archive_words({"manifest.json":private_raw,**input_words});need(len(native_input)<=9<<20,"Installed native ZIP bound")
 mods=(("neural_media_codecs","core/upstream/neural_media_codecs.py"),("neural_media_model","core/upstream/neural_media_model.py"),
  ("neural_media_tree","core/upstream/neural_media_tree.py"),("source_loader","core/phase/source_loader.py"),
  ("carry_reference","carry/carry_reference.py"),("carry_torch","carry/carry_torch.py"),
  ("recursive_ndu","dag/recursive_ndu.py"),("ndu_torch","dag/ndu_torch.py"),
  ("stateful_phase_media","stateful/stateful_phase_media.py"),("stateful_recursive","stateful/stateful_recursive.py"),
  ("stateful_actual","actual/stateful_actual.py"),("stateful_actual_records","actual/stateful_actual_records.py"),
  ("input_model","execution/input_model.py"),("joint_recording","joint/joint_recording.py"),
  ("backtrack_common","backtrack/backtrack_common.py"),("backtrack_inputs","backtrack/backtrack_inputs.py"),
  ("backtrack_run","backtrack/backtrack_run.py"))
 required={"schema":"actual-backtrack-three-fixed-result-v1","completed":True,"fixed_candidates":3,
  "complete_actual_trees":24,"actual_payload_occurrences":1824,"actual_leaf_scores":1752,
  "policy_nodes":216,"physical_edges":1944,"complete_parameter_checkpoints":3,"scientific_files":1890,
  "contexts":list(range(8,16)),"baseline_forward_calls":0,"new_encoder_calls":0,"new_gradient_calls":0,
  "new_gradient_norm_calls":0,"soft_proxy_calls":0,"cross_target_pairings":0,
  "selection_pending_external_native_and_retention":True,"paired_contrast_measured":False,
  "source_reused_training_inputs":True,"semantic_or_generalization_claim":False,
  "all_negative_candidates_retained":True,"original_failure_result_unchanged":True}
 cfg={"schema":"actual-backtrack-single-execution-v1","request_id":REQUEST,"profile":"private-ml-cpu600-as16g-art96m-v1",
  "process_profile":PROFILE,"private_manifest":identity(private_raw),"inputs":inputs,
  "metadata_members":{n:identity(b) for n,b in sorted(metadata.items())},"archive_member_mapping":mapping,
  "original_environment":binding["original_environment"],"science_source_manifest":identity(science_manifest_raw),
  "transport_source_manifest":identity(transport_manifest_raw),"old_source_manifest":identity(old_manifest_raw),
  "io_module_path":"execution/joint_io.py","adapter_module":"backtrack_run",
  "import_roots":["core/upstream","core/phase","carry","dag","stateful","actual","execution","joint","backtrack"],
  "modules":[{"name":n,"path":p} for n,p in mods],"declared_artifacts":list(USER),
  "science_file_caps":science_caps(),"science_raw_cap":96<<20,"science_file_cap":1890,
  "complete_raw_cap":128<<20,"complete_file_cap":4096,"archive_byte_cap":99614720,
  "minimum_free_work_bytes":512<<20,"scientific_deadline_seconds":510,"total_cooperative_seconds":576,
  "prices":protocol["quality"]["prices"],"required_result":required,"scientific_submit_limit":1,
  "automatic_retry":False,"selected_checkpoint_pending_external_exit_and_complete_retention":True}
 need(protocol["candidate_labels"]==list(LABELS) and protocol["steps"]==[.03125,.0078125,.001953125]
      and protocol["retention"]["scientific_files"]==len(cfg["science_file_caps"]),"Source scientific protocol agrees with transport")
 for row in cfg["modules"]:need(row["path"] in files,"Complete module closure")
 envelope={"schema":"actual-backtrack-source-envelope-v1","configuration":cfg,
  "files":[{"name":n,**identity(b),"text":b.decode()} for n,b in sorted(files.items())]}
 payload=encoded(envelope);need(len(payload)<=768<<10,"Installed embedded source envelope bound")
 template=files["execution/ENTRY_TEMPLATE.py"]
 for token in (b"__PAYLOAD_B64__",b"__PAYLOAD_SHA256__"):need(template.count(token)==1,"Unique template token")
 entry=template.replace(b"__PAYLOAD_B64__",base64.b64encode(zlib.compress(payload,9)))
 entry=entry.replace(b"__PAYLOAD_SHA256__",identity(payload)["sha256"].encode())
 ast.parse(entry);need(len(entry)<=256<<10,"Installed final ENTRY bound")
 for n,b in files.items():put(out/"source"/relative(n),b)
 contents={"ENTRY.py":entry,"EMBEDDED_PAYLOAD.json":payload,"CONFIGURATION.json":encoded(cfg),
  "PRIVATE_INPUT_MANIFEST.private.json":private_raw,"PRIVATE_NATIVE_INPUT.original.zip":native_input,
  "SOURCE_LOCATIONS.private.json":location_raw,"DECLARED_ARTIFACTS.json":encoded(list(USER))}
 for n,b in contents.items():put(out/n,b)
 manifest={"schema":"actual-backtrack-complete-execution-source-v1",
  "files":{n:git_identity(b) for n,b in sorted(files.items())},"entry":git_identity(entry),
  "payload":git_identity(payload),"configuration":git_identity(encoded(cfg)),
  "candidate_imports":0,"scientific_executions":0,"provider_operations":0}
 manifest_raw=encoded(manifest);put(out/"SOURCE_MANIFEST.json",manifest_raw)
 after={p:identity(read(p,max(4<<20,d["bytes"]))) for p,d in observed.items()}
 need(after==observed,"Every original source/input unchanged after source-only build")
 receipt={"schema":"actual-backtrack-source-build-v1","passed":True,"request_id":REQUEST,
  "source_before":observed,"source_after":after,"source_file_count":len(files),"source_raw_bytes":sum(map(len,files.values())),
  "entry":git_identity(entry),"payload":git_identity(payload),"configuration":git_identity(encoded(cfg)),
  "source_manifest":git_identity(manifest_raw),"private_manifest":identity(private_raw),
  "native_private_input_archive":identity(native_input),"private_inputs":inputs,
  "metadata_member_count":len(metadata),"all_selected_originals_preserved_byte_for_byte":True,
  "scientific_file_count":1890,"scientific_cap_sum":87850236,
  "byte_categories":{"declared_private_input_raw_max8MiB":private["total_bytes"],
   "private_manifest_separate_max128KiB":len(private_raw),"native_input_archive_separate_max9MiB":len(native_input),
   "entry_source_separate_max256KiB":len(entry),"internal_source_envelope_max768KiB":len(payload)},
  "user_declared_artifacts":list(USER),"automatic_native_artifacts":["hepta-input-attestation.json","hepta-process-resources.json"],
  "provider_logs":["stdout","stderr"],"complete_original_count":30,"candidate_imports":0,
  "scientific_executions":0,"provider_operations":0,"old_gradient_or_before_numerically_replayed":False}
 put(out/"BUILD_RECEIPT.json",encoded(receipt))
 fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 print(json.dumps({k:receipt[k] for k in ("passed","request_id","source_file_count","source_raw_bytes",
  "entry","payload","configuration","source_manifest","private_manifest","native_private_input_archive",
  "byte_categories","scientific_executions","provider_operations")},sort_keys=True))
if __name__=="__main__":main()
