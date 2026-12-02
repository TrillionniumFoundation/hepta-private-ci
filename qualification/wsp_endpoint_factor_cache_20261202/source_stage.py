import hashlib,json,os,pathlib,stat,subprocess,sys,time,traceback
start=time.monotonic();os.umask(0o077);p=json.load(sys.stdin)
root=pathlib.Path("/home/qian-qi/hepta-runtime-wsp-endpoint-factor-cache-20261202-3fa")
base=pathlib.Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-20261202-3fa-source")
seal=pathlib.Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-actual-20261202-3fa/build_example_continuation_v2/SOURCE_SEAL.json")
def sha(x):return hashlib.sha256(x).hexdigest()
def blob(x):return hashlib.sha1(b"blob "+str(len(x)).encode()+b"\0"+x).hexdigest()
def enc(x):return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def put(path,raw):
 path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
root.mkdir(mode=0o700);put(root/"SOURCE_STAGE.py",p["stage"].encode())
try:
 raw=seal.read_bytes();assert sha(raw)=="592841a7c06e4e9eab5280266e2f86e5ba509aa6fd21849d1b981d6f872fa340"
 expected=json.loads(raw)["expected_git_blobs"];assert len(expected)==5599
 for name,wanted in sorted(expected.items()):
  src=base/name;assert src.is_file() and not src.is_symlink()
  data=src.read_bytes();assert blob(data)==wanted,name
  if name not in p["files"]:
   put(root/name,data);os.chmod(root/name,stat.S_IMODE(src.stat().st_mode))
 for name,record in sorted(p["files"].items()):
  data=record["content"].encode();assert blob(data)==record["blob"],name
  put(root/name,data);expected[name]=record["blob"]
 assert len(expected)==5603
 for name,wanted in sorted(expected.items()):assert blob((root/name).read_bytes())==wanted,name
 put(root/"EXPECTED_PREFORMAT_GIT_BLOBS.json",enc(expected))
 r=subprocess.run(["/home/qian-qi/.cargo/bin/cargo","+1.95.0","fmt","--all"],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 put(root/"FMT.stdout",r.stdout);put(root/"FMT.stderr",r.stderr);assert r.returncode==0
 formatted={name:{"bytes":len((root/name).read_bytes()),"sha256":sha((root/name).read_bytes()),"git_blob":blob((root/name).read_bytes())} for name in p["files"]}
 drift=[name for name in expected if name not in p["files"] and blob((root/name).read_bytes())!=expected[name]]
 assert not drift
 result={"schema":"hepta.endpoint-factor-cache.source-preparation.v1","status":"PASS","source_commit_before_fmt":p["commit"],"source_tree_before_fmt":p["tree"],"full_source_files":5603,"formatted_files":formatted,"other_source_drift":drift,"new_model_forwards":0,"new_policy_dp":0,"wall_seconds":time.monotonic()-start}
except BaseException as e:
 result={"schema":"hepta.endpoint-factor-cache.source-preparation.v1","status":"FAILED_PREFIX_RETAINED","error":str(e),"traceback":traceback.format_exc(),"new_model_forwards":0,"new_policy_dp":0,"wall_seconds":time.monotonic()-start}
put(root/"PREPARATION.json",enc(result));print(json.dumps(result));sys.exit(0 if result["status"]=="PASS" else 2)
