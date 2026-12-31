import copy,hashlib,io,json,os,resource,sys,time,zipfile
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
packet=json.load(sys.stdin);cpu=time.process_time();wall=time.monotonic()
old=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-unit-f64-gram9-v1-debb7f791085-20261231")
prior=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-fullgram-v1-debb7f791085-20261231")
dest=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-unit9-cse-source-v1-debb7f791085-20261231")
dest.mkdir(mode=0o700,exist_ok=False);(dest/"candidate").mkdir(mode=0o700)
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,ensure_ascii=True)+"\n").encode()
def identity(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(name,b):
 path=dest/name
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return identity(b)
def pin(path,sha):
 b=path.read_bytes()
 if len(b)>(4<<20) or hashlib.sha256(b).hexdigest()!=sha:raise ValueError("fixed source identity")
 return b
original=pin(old/"candidate/unit_f64_gram9.core.json","293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f")
driver=pin(old/"candidate/run_unit9.py","7a02029d826b1875bc3fc78ab9db40b7183050eb678be48bcbd3fba5d7b50fff")
manifest_raw=pin(prior/"compiler_manifest.private.json","dbeec747ad32590b41b41a631aad0efdb1600601b50feabd862eccf5ccd537b2")
manifest=json.loads(manifest_raw)
if manifest["commit"]!="4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05" or manifest["file_count"]!=55 or manifest["total_bytes"]!=748849:raise ValueError("compiler closure header")
def verify_closure():
 total=0
 for item in manifest["files"]:
  rel=Path(item["path"])
  if rel.is_absolute() or ".." in rel.parts:raise ValueError("compiler member path")
  b=pin(prior/"compiler/Hepta"/rel,item["sha256"])
  if len(b)!=item["bytes"]:raise ValueError("compiler member size")
  total+=len(b)
 if total!=748849 or len(manifest["files"])!=55:raise ValueError("compiler closure total")
verify_closure()
files={n:c.encode() for n,c in packet["sources"].items()}
files["generate_source_only.py"]=packet["stage_source"].encode()
for name,b in files.items():save(name,b)
tg={"__name__":"cse_transform_source_only"};cg={"__name__":"cse_independent_check_source_only"}
exec(compile(files["transform_local_cse.py"].decode(),"transform_local_cse.py","exec"),tg)
exec(compile(files["check_cse_candidate.py"].decode(),"check_cse_candidate.py","exec"),cg)
candidate,proof=tg["transform"](original)
result=cg["check"](original,candidate,proof)
if result["removed_by_opcode"]!={"const":220,"int.mul.checked":22} or result["original_nodes"]!=1227 or result["retained_nodes"]!=985:raise ValueError("frozen static counts differ")
files["original.unit_f64_gram9.core.json"]=original;save("original.unit_f64_gram9.core.json",original)
files["candidate/unit_f64_gram9.core.json"]=candidate;save("candidate/unit_f64_gram9.core.json",candidate)
files["candidate/run_unit9.py"]=driver;save("candidate/run_unit9.py",driver)
files["NODE_MAP.json"]=enc(proof);save("NODE_MAP.json",files["NODE_MAP.json"])
files["STRUCTURAL_CHECK.json"]=enc(result);save("STRUCTURAL_CHECK.json",files["STRUCTURAL_CHECK.json"])
refusals=[]
def refuse(label,changed,proof_changed,expected_text):
 raw=enc(changed);proof_changed=copy.deepcopy(proof_changed)
 proof_changed["candidate_sha256"]=hashlib.sha256(raw).hexdigest();proof_changed["candidate_bytes"]=len(raw)
 try:cg["check"](original,raw,proof_changed)
 except (ValueError,KeyError) as error:
  if expected_text not in str(error):raise ValueError("negative case rejected at wrong gate: "+label+" "+str(error))
  refusals.append({"case":label,"rejected":True,"gate":str(error),"byte_hash_rebound_for_structural_test":True})
 else:raise ValueError("invalid candidate accepted: "+label)
parsed=json.loads(candidate)
changed=copy.deepcopy(parsed)
where=next(op for fn in changed["functions"] for b in fn["blocks"] for op in b["ops"] if op["op"]=="const" and type(op["attrs"].get("value")) is int and abs(op["attrs"]["value"])>(1<<53)-1)
where["attrs"]["value"]+=1
refuse("large_literal_not_silently_rewritten",changed,proof,"retained operation differs")
changed=copy.deepcopy(parsed)
block=next(b for fn in changed["functions"] for b in fn["blocks"] if any(op["op"]=="buffer.store.u64.le" for op in b["ops"]))
index=next(i for i,op in enumerate(block["ops"]) if op["op"]=="buffer.store.u64.le")
del block["ops"][index]
refuse("resource_store_cannot_disappear",changed,proof,"retained operation differs")
changed=copy.deepcopy(parsed)
block=next(b for fn in changed["functions"] for b in fn["blocks"] if b["term"]["op"]=="jump")
block["term"]["target"]="invalid_changed_edge"
refuse("control_flow_target_cannot_change",changed,proof,"control-flow or terminator changed")
bad_proof=copy.deepcopy(proof)
node=next(n for b in bad_proof["nodes"] for n in b["nodes"] if n["action"]=="REUSE")
node["witness_original_index"]=node["original_index"]
refuse("witness_must_dominate_in_same_block",parsed,bad_proof,"witness must be earlier retained node")
files["SOURCE_REFUSALS.json"]=enc({"schema":"pft.unit9-cse-structural-negative-cases.v1","cases":refusals,"official_verifier_run":False,"new_native_calls":0})
save("SOURCE_REFUSALS.json",files["SOURCE_REFUSALS.json"])
binding={"schema":"pft.unit9-cse-future-build-consumption-binding.public.v1",
 "state":"SOURCE_ONLY_NO_EXECUTION_PROTOCOL_OR_HIA_BUILD",
 "driver":{"path":"candidate/run_unit9.py",**identity(driver)},
 "Core_consumed_by_driver":{"path":"candidate/unit_f64_gram9.core.json",**identity(candidate)},
 "source_expression":"build_core(read(CANDIDATE / 'unit_f64_gram9.core.json').decode('utf-8'), ...)",
 "official_entry":"hepta.hia_core_api.build_core",
 "kwargs":{"backend":"native","kind":"shared","target":"x86_64-unknown-linux-gnu","foreign_buffer_exports":[["pft_unit_f64_gram9",46656]]},
 "compiler_commit":manifest["commit"],"compiler_manifest":identity(manifest_raw),
 "compiler_files_checked":55,"compiler_total_bytes_checked":748849,
 "original_generator_not_executed_by_driver_build":True,
 "new_source_scope_requires_new_full_protocol_and_source_bookends_before_build":True,
 "new_HIA_compilations":0,"new_target_native_calls":0}
files["BUILD_BINDING.public.json"]=enc(binding);save("BUILD_BINDING.public.json",files["BUILD_BINDING.public.json"])
private_binding={**binding,"root":str(dest),"compiler_root":str(prior/"compiler/Hepta")}
save("BUILD_BINDING.private.json",enc(private_binding))
save("compiler_manifest.private.json",manifest_raw)
save("SOURCE_REQUEST.private.json",enc(packet))
verify_closure()
if (old/"candidate/unit_f64_gram9.core.json").read_bytes()!=original or (old/"candidate/run_unit9.py").read_bytes()!=driver:raise ValueError("original bookend")
if (dest/"candidate/run").exists():raise ValueError("unexpected execution artifacts")
source_manifest={"schema":"pft.unit9-cse-source-manifest.v1","status":"SOURCE_GENERATED_STATIC_CHECKED_NOT_COMPILED",
 "compiler_commit":manifest["commit"],"compiler_manifest":identity(manifest_raw),
 "original_Core":identity(original),"candidate_Core":identity(candidate),
 "files":{n:identity(b) for n,b in sorted(files.items())},
 "new_HIA_compilations":0,"new_target_native_calls":0,"new_Gram_evaluations":0}
files["SOURCE_MANIFEST.json"]=enc(source_manifest);save("SOURCE_MANIFEST.json",files["SOURCE_MANIFEST.json"])
def gitid(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
allow={"schema":"pft.unit9-cse-source-public-allowlist.v1","no_private_B_or_runtime_account_receipts":True,
 "files":[{"name":n,**identity(b),"git_blob_sha1":gitid(b)} for n,b in sorted(files.items())]}
files["PUBLIC_FILES.json"]=enc(allow);save("PUBLIC_FILES.json",files["PUBLIC_FILES.json"])
payload=[{"name":n,"content":b.decode(),**identity(b),"git_blob_sha1":gitid(b)} for n,b in sorted(files.items())]
save("PUBLIC_PAYLOAD.private.json",enc(payload))
cost={"schema":"pft.unit9-cse-source-generation-cost.v1","status":"STATIC_SOURCE_ONLY_COMPLETED",
 "cpu_seconds_before_packaging":time.process_time()-cpu,"wall_seconds_before_packaging":time.monotonic()-wall,
 "original_nodes":1227,"kept_nodes":985,"reused_nodes":242,"negative_checks":len(refusals),
 "compiler_source_files_verified_twice":55,
 "official_verifier_runs":0,"new_HIA_compilations":0,"target_shared_image_loads":0,"new_native_calls":0,"new_Gram_evaluations":0,
 "limits":{"cpu_soft":5,"cpu_hard":6,"AS":268435456,"FSIZE":4194304,"NOFILE":64}}
save("SOURCE_ONLY_RESULT.private.json",enc(cost))
members={}
for path in sorted(dest.rglob("*")):
 if path.is_file():members[str(path.relative_to(dest))]=path.read_bytes()
members["ARCHIVE_MANIFEST.json"]=enc({"schema":"pft.unit9-cse-source-private-archive.v1","members":{n:identity(b) for n,b in members.items()}})
buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in members.items():z.writestr(n,b)
blob=buf.getvalue();save("PFT_HIA_Unit9_CSE_SOURCE_20261231.private.zip",blob)
with zipfile.ZipFile(io.BytesIO(blob)) as z:
 if sorted(z.namelist())!=sorted(members):raise ValueError("archive member list")
 for n,b in members.items():
  if z.read(n)!=b:raise ValueError("archive member bytes")
receipt={"schema":"pft.unit9-cse-source-freeze-receipt.v1","status":"STATIC_SOURCE_ONLY_COMPLETED",
 "root":str(dest),"archive":{**identity(blob),"members":len(members),"path":str(dest/"PFT_HIA_Unit9_CSE_SOURCE_20261231.private.zip")},
 "candidate_Core":identity(candidate),"node_map":identity(files["NODE_MAP.json"]),
 "public_files":[{"name":n,**identity(b)} for n,b in sorted(files.items())],
 "self_cpu_seconds_including_packaging":time.process_time()-cpu,"wall_seconds_including_packaging":time.monotonic()-wall,
 "source_counts":{"original":1227,"kept":985,"reused":242,"negative_checks":len(refusals)},
 "new_HIA_compilations":0,"new_native_calls":0,"new_Gram_evaluations":0}
save("FREEZE_RECEIPT.private.json",enc(receipt));print(json.dumps(receipt,sort_keys=True),flush=True)
