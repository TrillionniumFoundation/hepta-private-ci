import pathlib,subprocess,os,sys,json,hashlib,time,resource
root=pathlib.Path("/home/qian-qi/work/hepta-decentral-native-ed6d/trainer-bridge-v1")
frozen=pathlib.Path("/home/qian-qi/work/chain-decentral-native-ed6d/trainer-bridge-v1/frozen")
chain=pathlib.Path("/home/qian-qi/work/chain-decentral-native-ed6d/repository/scripts")
training=frozen/"partitions/training.jsonl";parent=frozen/"parent.json";spec=frozen/"trainer-contract.json"
paths=[training,parent,spec,root/"fit_cell_head.py",root/"mergeable_readout.py",chain/"dev_native_head_evaluation.py",chain/"dev_owned_evaluation.py"]
sha=lambda b:hashlib.sha256(b).hexdigest()
before={str(p):sha(p.read_bytes()) for p in paths}
env=os.environ.copy();env.update({"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
receipt={"profile":"hepta.research.cellhead-bridge.external-execution.v1","input_and_source_sha256_before":before,"environment":{"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"},"steps":[]}
def invoke(name,train,out):
 argv=["/usr/bin/python3","-B",str(root/"fit_cell_head.py"),"--training",str(train),"--parent",str(parent),"--spec",str(spec),"--solver",str(root/"mergeable_readout.py"),"--chain-scripts",str(chain),"--output",str(out)]
 t=time.perf_counter_ns()
 with (root/(name+".stdout.log")).open("xb") as stdout,(root/(name+".stderr.log")).open("xb") as stderr:
  child=subprocess.Popen(argv,cwd=root,env=env,stdout=stdout,stderr=stderr)
  _,status,usage=os.wait4(child.pid,0);child.returncode=os.waitstatus_to_exitcode(status)
 step={"name":name,"argv":argv,"cwd":str(root),"exit_code":child.returncode,"wall_ns":time.perf_counter_ns()-t,"owned_user_seconds":usage.ru_utime,"owned_system_seconds":usage.ru_stime,"owned_peak_rss_kib":usage.ru_maxrss,"stdout_sha256":sha((root/(name+".stdout.log")).read_bytes()),"stderr_sha256":sha((root/(name+".stderr.log")).read_bytes())}
 receipt["steps"].append(step);(root/"EXTERNAL_EXECUTION.json").write_text(json.dumps(receipt,indent=2)+"\n");print(json.dumps(step),flush=True)
 print((root/(name+".stdout.log")).read_text(),flush=True); print((root/(name+".stderr.log")).read_text(),flush=True)
 return child.returncode
for name in ["run-001","run-002"]:
 code=invoke(name,training,root/name)
 if code:raise SystemExit(code)
first=(root/"run-001/candidate.json").read_bytes();second=(root/"run-002/candidate.json").read_bytes()
assert first==second,"candidate bytes differ across fresh processes"
assert (root/"run-001/mapped_training.json").read_bytes()==(root/"run-002/mapped_training.json").read_bytes(),"mapped numerical records differ"
receipt["replay"]={"candidate_bytes_identical":True,"candidate_sha256":sha(first),"mapped_numerics_identical":True,"processes":2}
sys.path.insert(0,str(chain));import dev_native_head_evaluation as native
rows=[]
for index,(x,label) in enumerate([(-1,"read"),(1,"search")]):
 features=[x,0]
 rows.append({"task_id":"overflow:task:"+str(index),"cluster_id":"overflow:cluster:"+str(index),"source_event_sha256":sha(("overflow:event:"+str(index)).encode()),"outcome_receipt_sha256":sha(("overflow:outcome:"+str(index)).encode()),"features_q24":features,"feature_digest":native.feature_digest(features),"expected_action_id":label})
negative=root/"overflow-training.jsonl";negative.write_bytes(b"".join(native.canonical(row)+b"\n" for row in rows))
code=invoke("overflow-control",negative,root/"overflow-output")
err=(root/"overflow-control.stderr.log").read_text()
assert code!=0 and "fitted Q24 coefficients exceed CellHead range" in err,"overflow control did not reject in intended gate"
assert not (root/"overflow-output").exists(),"overflow control published an output"
receipt["overflow_control"]={"rejected":True,"failure_gate":"fitted Q24 coefficients exceed CellHead range","candidate_published":False,"input_sha256":sha(negative.read_bytes())}
receipt["input_and_source_sha256_after"]={str(p):sha(p.read_bytes()) for p in paths}
assert receipt["input_and_source_sha256_after"]==before,"source or frozen input changed"
receipt["source_and_input_unchanged"]=True
(root/"EXTERNAL_EXECUTION.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"complete":True,"receipt":receipt}),flush=True)
