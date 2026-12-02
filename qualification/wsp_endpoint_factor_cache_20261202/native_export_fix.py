import hashlib,json,os,pathlib,stat,subprocess,sys
os.umask(0o077);p=json.load(sys.stdin)
root=pathlib.Path("/home/qian-qi/hepta-runtime-wsp-endpoint-factor-cache-20261202-3fa")
out=root/"SOURCE_VISIBILITY_FIX_V2";out.mkdir(mode=0o700)
path=root/"src/mcp/weight_semantic.rs";before=path.read_bytes()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
assert blob(before)==p["old_blob"] and path.stat().st_nlink==1 and not path.is_symlink()
def write(path,raw):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
write(out/"old_weight_semantic.rs",before)
write(out/"FIX.py",p["script"].encode())
tmp=path.with_name("weight_semantic.cache-v2.tmp")
write(tmp,p["source"].encode());os.replace(tmp,path)
run=subprocess.run(["/home/qian-qi/.cargo/bin/cargo","+1.95.0","fmt","--all"],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
write(out/"FMT.stdout",run.stdout);write(out/"FMT.stderr",run.stderr)
assert run.returncode==0
data=path.read_bytes();result={"schema":"hepta.endpoint-cache.research-export-fix.v1","old_blob":p["old_blob"],"new_blob":blob(data),"new_sha256":hashlib.sha256(data).hexdigest(),"new_bytes":len(data),"mathematical_core_changed":False,"new_model_forwards":0,"new_policy_dp":0}
write(out/"RESULT.json",(json.dumps(result,sort_keys=True)+"\n").encode());print(json.dumps(result))
