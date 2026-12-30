import base64,hashlib,json,os,pathlib,sys
base=pathlib.Path("/home/qian/hepta-hia-release-e8e4620c-270d-r3")
workspace=base/"binary-readiness-v1/ordinary-stdio/workspace"
task=workspace/"c072-native-checkpoint-chain-20261230"
config=base/"binary-readiness-v1/ordinary-stdio/runtime.json"
binary=base/"bin/hepta-runtime"
def sha(path):
 with pathlib.Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
assert sha(binary)=="ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664"
assert sha(config)=="8aacd687664f4fd8d71a904565471541ebd303c58690091b2e6bfc68f15e4134"
cfg=json.loads(config.read_text())
assert cfg["controller_workspace_roots"]==[str(workspace)]
assert cfg["state_dir"]==str(base/"binary-readiness-v1/ordinary-stdio/state")
assert workspace.resolve(strict=True)==workspace
payload=json.loads(sys.stdin.buffer.read())
expected={"source_adapter.safetensors":"94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0","exact_patch_request.private.json":"75067859014878e2ff04d8b9d32c5f78a54a3772bfce4290c0c8db2be0fc509b","run_native_artifact_chain.py":"dd77cee4d5a83ba735265679d5e7e5b551ec91940ca65fbaf5113bf2659e6d17","PROTOCOL.json":"8deb43a424808fd11a9d4f3240a3aaf5ba7a27f4c5d4252b3039b9214319bb56"}
assert set(payload)==set(expected)
content={name:base64.b64decode(value,validate=True) for name,value in payload.items()}
assert all(hashlib.sha256(content[name]).hexdigest()==value for name,value in expected.items())
assert len(content["source_adapter.safetensors"])==9988
os.umask(0o077)
rootfd=os.open(workspace,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:
 os.mkdir(task.name,0o700,dir_fd=rootfd)
 taskfd=os.open(task.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=rootfd)
 try:
  for name,raw in content.items():
   fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=taskfd)
   with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
  os.fsync(taskfd)
 finally:os.close(taskfd)
 os.fsync(rootfd)
finally:os.close(rootfd)
print(json.dumps({"schema":"hepta.wsp.native-artifact-private-stage.v1","status":"STAGED","path":str(task),"directory_mode":oct(task.stat().st_mode&0o777),"files":[{"name":name,"bytes":len(content[name]),"sha256":expected[name],"mode":oct((task/name).stat().st_mode&0o777)} for name in sorted(content)],"binary_sha256":sha(binary),"config_sha256":sha(config),"native_mcp_started":False,"config_modified":False},indent=2))
