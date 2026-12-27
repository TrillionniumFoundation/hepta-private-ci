import datetime,hashlib,json,pathlib,subprocess,time
root=pathlib.Path("/tmp/wsp601614-q147-colab-router-v1")
request="wsp601614-q147-stdlib-colab-9ad3e38c-v1"
cmd=["/home/qian-qi/.local/bin/hepta-compute","collect","--request-id",request]
started=datetime.datetime.now(datetime.timezone.utc).isoformat(); t=time.monotonic()
with (root/"COLLECT.stdout").open("xb") as out,(root/"COLLECT.stderr").open("xb") as err:
 p=subprocess.Popen(cmd,stdout=out,stderr=err,start_new_session=True)
 try: rc=p.wait(timeout=240)
 except subprocess.TimeoutExpired:
  import os,signal
  os.killpg(p.pid,signal.SIGTERM)
  try: p.wait(timeout=5)
  except subprocess.TimeoutExpired: os.killpg(p.pid,signal.SIGKILL); p.wait()
  rc=None
row={"schema":"hepta.Q147.colab_collect_command.v1","request_id":request,"argv":cmd,"started_utc":started,"wall_seconds":time.monotonic()-t,"exit_code":rc,"read_collection_only":True,"new_optimization_or_candidate":False}
for name in ("stdout","stderr"):
 b=(root/("COLLECT."+name)).read_bytes()
 row[name]=b.decode("utf-8")
 row[name+"_sha256"]=hashlib.sha256(b).hexdigest()
(root/"COLLECT_RECEIPT.json").write_text(json.dumps(row,sort_keys=True,indent=2)+"\n")
print(json.dumps(row,sort_keys=True))
