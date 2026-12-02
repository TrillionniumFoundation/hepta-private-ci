import json,os,re,signal,subprocess,sys,time
spec=json.load(sys.stdin)
assert spec["schema"]=="hepta.original4324.two-binary-intake.v1"
assert spec["source_commit"]=="860ea4e1d0722f7fab3a5c1736b7cab59dc53830"
dest="/home/qian-qi/.local/share/hepta-wsp/workloads/neuron3fa-b49-sign-then-q-v1/original4324_single_row_execution_v1/bin"
assert spec["destination_bin"]==dest
prefix="/home/qian-qi/hepta-runtime-wsp-original4324-partial-row-20261202-3fa/"
started=time.monotonic(); records=[]
names=[x["name"] for x in spec["transfers"]]
assert 4<=len(names)<=8 and len(set(names))==len(names)
assert not any(x in {"INTAKE_SPEC.json","intake_receiver.py","BINARY_RUNTIME_RECEIPT.json"} or x.startswith("SERDE_") for x in names)
for entry in spec["transfers"]:
 assert re.fullmatch(r"[A-Za-z0-9_.-]+",entry["name"])
 assert entry["source"].startswith(prefix) and re.fullmatch(r"[A-Za-z0-9_./-]+",entry["source"])
 assert ".." not in entry["source"].split("/")
 remaining=135-(time.monotonic()-started)
 assert remaining>5
 args=["/usr/bin/scp","-3","-p","-o","BatchMode=yes","-o","ConnectTimeout=12","desktop-ts:"+entry["source"],"rog-ts:"+dest+"/"+entry["name"]]
 record={"name":entry["name"],"expected_sha256":entry["sha256"],"expected_bytes":entry["bytes"],"started":True}
 print(json.dumps({"phase":"requested",**record}),flush=True)
 run=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  stdout,stderr=run.communicate(timeout=min(40,remaining-5))
 except subprocess.TimeoutExpired:
  record["timed_out"]=True
  try:os.killpg(run.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  stdout,stderr=run.communicate(timeout=min(5,max(.01,135-(time.monotonic()-started))))
 cleanup_deadline=min(time.monotonic()+5,started+135)
 group_gone=False
 while time.monotonic()<cleanup_deadline:
  try:os.killpg(run.pid,0)
  except ProcessLookupError:group_gone=True;break
  time.sleep(.02)
 record.update({"exit_code":run.returncode,"owned_process_group_disappeared":group_gone,"stdout":stdout.decode("utf-8","replace"),"stderr":stderr.decode("utf-8","replace")})
 records.append(record);print(json.dumps(record),flush=True)
 assert run.returncode==0 and group_gone and not record.get("timed_out")
print(json.dumps({"status":"bytes_relayed_destination_verification_pending","records":records,"private_model_forwards":0,"wall_seconds":time.monotonic()-started}),flush=True)
