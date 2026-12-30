import ast,base64,hashlib,json,os,stat,sys,zlib
from pathlib import Path
p=json.load(sys.stdin);C=Path(p["C"]);B=C/"execution/global_ndu_training_bundle_rog_v2";O=C/"global_ndu_training_execution_bindings_v3"
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path,expected):
 raw=path.read_bytes();assert identity(raw)==expected,str(path);return raw
def save(name,value):
 path=O/name;raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
 with path.open("xb") as f:os.chmod(path,0o600);f.write(raw)
 return {"path":str(path),**identity(raw)}
source=read(B/"source.py",{"bytes":204940,"sha256":"0cbc14e130379361bd5f4f70aa698cf7c8a728b52977528936eae1d2b56c0079"})
packet_raw=read(B/"PACKET.json",{"bytes":169481,"sha256":"73212cbf3ae6e705413737792e59c43d695e57906a00844856750a47a10451e5"})
run_raw=read(B/"RUN_FREEZE_V2.json",{"bytes":22450,"sha256":"a6ec7d2bfb0a2255b49dbb745e95adbaa614b9d228e0f4a0906b72f9ba45a82b"})
receipt=json.loads(read(B/"BUILD_RECEIPT.json",{"bytes":44366,"sha256":"9e542525ff7af8e3707b20b520d5d122ee7bfbd38de7d452b95f1f2f8967ce12"}))
packet=json.loads(packet_raw);run=json.loads(run_raw);members={};asts=0
for name,row in packet["sources"].items():
 f=Path(name);assert not f.is_absolute() and ".." not in f.parts
 raw=zlib.decompress(base64.b85decode(row["compressed_b85"]));assert identity(raw)==row["identity"]==run["packet_members"][name]
 members[name]=raw
 if name.endswith(".py"):ast.parse(raw,filename=name);asts+=1
assert len(members)==52 and len([n for n in members if n.startswith("science_repo/")])==33
template=members["transport/PUBLIC_ENTRY_TEMPLATE.py"].decode()
values={"DRIVER_B64":base64.b64encode(members["transport/TRANSPORT_DRIVER.py"]).decode(),"HELPER_B64":base64.b64encode(members["transport/transport_io.py"]).decode(),"PACKET_B85":base64.b85encode(zlib.compress(packet_raw,9)).decode(),"DRIVER_SHA":identity(members["transport/TRANSPORT_DRIVER.py"])["sha256"],"HELPER_SHA":identity(members["transport/transport_io.py"])["sha256"],"PACKET_SHA":identity(packet_raw)["sha256"]}
for name,value in values.items():template=template.replace("__"+name+"__",value)
assert template.encode()==source;ast.parse(source)
assert receipt["original_identities_before"]==receipt["original_identities_after"]
for name,pin in receipt["original_identities_after"].items():read(Path(name),pin)
for name,pin in run["private_inputs"].items():
 path=B/"private_inputs"/name;st=path.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o600
 read(path,pin)
assert len(run["private_inputs"])==14 and sum(x["bytes"] for x in run["private_inputs"].values())==3248049
assert run["expected_environment"]=={"python":"3.12.3","torch":"2.9.1+cpu","cuda":None} and run["execution_route"]=="rog"
res=run["resources"]
for k,v in {"affinity_cpus":1,"torch_threads":1,"interop_threads":1,"per_process_rlimit_as_bytes":17179869184,"requested_H_memory_max_bytes":2147483648,"scientific_activity_seconds":450,"scientific_tree_seconds":540,"external_task_seconds":600}.items():assert res[k]==v,k
assert run["declared_user_artifact_count"]==29 and run["provider_reserved_artifacts_added_separately"]==2
assert run["artifacts"]["user_total_cap_bytes"]+run["artifacts"]["reserved_provider_maximum_bytes"]==run["artifacts"]["inclusive_provider_cap_bytes"]==100663296
A=Path(run["proposed_execution_directory"]);assert not A.exists()
invocation={"host":"rog","executable":"/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python","args":["-B",str(B/"source.py")],"cwd":str(A),"env":{"HEPTA_PRIVATE_INPUT_ROOT":str(B/"private_inputs"),"OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","CUDA_VISIBLE_DEVICES":"","PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1"},"idempotency_key":"ndu-global-ndu-training-actual-rog-ca8ebade3ce1-v2","cpu_quota_percent":100,"memory_max_bytes":2147483648,"timeout_seconds":600,"nice":10}
assert run["rog_argv"]==[invocation["executable"]]+invocation["args"]
iid=save("ROG_INVOCATION_V2.json",invocation)
A.mkdir(mode=0o700);assert not any(A.iterdir())
review={"schema":"hepta.global-ndu-training-runtime-preflight.v2","all_exact":True,"source":identity(source),"run":identity(run_raw),"packet":identity(packet_raw),"packet_members":52,"scientific_sources":33,"ast_members":asts,"exact_entry_regenerated":True,"private_input_files":14,"private_input_bytes":3248049,"original_identities_rechecked":len(receipt["original_identities_after"]),"expected_environment":run["expected_environment"],"invocation":iid,"actual_directory_previously_existed":False,"new_empty_actual_directory_created_after_identity_checks":True,"scientific_calls":0,"torch_imports":0,"tensor_deserializations":0,"actual_memory_limit_unobserved_until_execution":True,"root_execution_approval_already_received":True}
rid=save("PREFLIGHT_REVIEW_V2.json",review)
with (O/"RUN_PREFLIGHT_V2.py").open("x") as f:os.chmod(O/"RUN_PREFLIGHT_V2.py",0o600);f.write(p["script"])
print(json.dumps({"preflight":rid,"invocation":iid,"all_exact":True,"scientific_calls":0},sort_keys=True))
