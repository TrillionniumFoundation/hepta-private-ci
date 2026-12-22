import base64,hashlib,json,os,stat,sys,time,zlib
from pathlib import Path
START=time.monotonic()
raw=sys.stdin.buffer.read(32769)
assert len(sys.argv)==2 and 0<len(raw)<=32768 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
c=json.loads(raw);i=c["route_index"]
assert c["schema"]=="hepta.lossless-j2-cold-reception.v1" and type(i) is int and 0<=i<4
ROUTES=json.loads("[{\"route\":\"identity\",\"root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-00\",\"cold_native_request\":{\"bytes\":401983,\"sha256\":\"d8c4c67d9de4745ae3ea911e5367be3e2be4c16743cb0bcb56437ec3a27af9c7\",\"git_blob\":\"30b2a91c3b71e6d3b4056e8798c6a4fe78effdd4\"},\"envelope\":{\"bytes\":330733,\"sha256\":\"78f7aa19a9480385a4af7ab1fc41f2be89211e9bd89771865663701a341f77fb\",\"git_blob\":\"f720cda8a47c3f68ace3bf2e2d3e18041f7d4e09\"},\"owning_task\":\"ndu-j2-cold-identity-v1\",\"run_nonce\":\"53ec2d07d26f29388766d15e1ab9c6df\"},{\"route\":\"selected_overwrite\",\"root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-01\",\"cold_native_request\":{\"bytes\":402732,\"sha256\":\"f34e5b962991138e71dfca4a90833751c97bdee7739e2d9f303379db3d8f46ca\",\"git_blob\":\"846632d5996138af4faef5bd65700874258a9dce\"},\"envelope\":{\"bytes\":331442,\"sha256\":\"ca5491f7bb58bf5521c6fec48aa70556adcebec65c49d6b0f14f865dccd9ead0\",\"git_blob\":\"d4e71d9e44070cd3944ddd54ebcaba26c1a6b27f\"},\"owning_task\":\"ndu-j2-cold-selected-overwrite-v1\",\"run_nonce\":\"46bea655e45e09e3de804a08a4f680b1\"},{\"route\":\"selected_residual_quarter\",\"root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-02\",\"cold_native_request\":{\"bytes\":402746,\"sha256\":\"e31a576bdfa3354e39b66808301ab511c226108a161d9c7814098d7e7b3f0a8f\",\"git_blob\":\"1429d3c2f5057d77b100837883cb975015a74a29\"},\"envelope\":{\"bytes\":331456,\"sha256\":\"2dac6dc21c24dd889fce0a81a4816d9474f2ca4bae3cb38fbaa6bb568c14f6ed\",\"git_blob\":\"fffe8088848fb39bda3f5c18c58a7fc0e08a6e84\"},\"owning_task\":\"ndu-j2-cold-selected-residual-quarter-v1\",\"run_nonce\":\"e87801b20c1426da20efd5b8b89cfc4c\"},{\"route\":\"numeric_identity_text_head\",\"root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-03\",\"cold_native_request\":{\"bytes\":402412,\"sha256\":\"94934a773ab76483a0f870d17750ac6dc2978bf0b918530690f5ff39fa7845ea\",\"git_blob\":\"ad0b6f293e65630e68bad8b377e4854530dc88c8\"},\"envelope\":{\"bytes\":331152,\"sha256\":\"ceba2ef0773701098137480d8266c4fa6051ef5127e66993a455fb4d073ca5ce\",\"git_blob\":\"c7bb06035e6375b39ef8e75d78f4dc710b8b5ea0\"},\"owning_task\":\"ndu-j2-cold-numeric-identity-text-head-v1\",\"run_nonce\":\"ccd12ce91d29dd84d5dc9cfe05678938\"}]")
r=ROUTES[i];root=Path(r["root"])
assert c["route"]==r["route"] and c["cold_native_request"]==r["cold_native_request"]
assert c["root"]==str(root) and root.resolve(strict=True)==root
allowed={"ROG_RESULT.json","ROG_MANIFEST.json","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/J2_COLD_MEDIA_0.bin","work/J2_COLD_MEDIA_1.bin","work/J2_COLD_RESULT.json","J2_COLD_CHILD.stdout","J2_COLD_CHILD.stderr"}
assert set(c)=={"schema","route_index","route","root","cold_native_request","files"}
assert [x["path"] for x in c["files"]]==["ROG_RESULT.json","ROG_MANIFEST.json"]
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(p,expected):
 assert p.parent.resolve(strict=True)==p.parent
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  s=os.fstat(f.fileno());assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600 and s.st_size==expected["bytes"]<=4194304
  b=f.read(4194305);t=os.fstat(f.fileno());z=p.lstat()
  identity=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns,x.st_mode,x.st_uid,x.st_nlink)
  assert identity(s)==identity(t)==identity(z) and pin(b)=={k:expected[k] for k in ("bytes","sha256","git_blob")}
 return b
originals={r["path"]:read(root/r["path"],r) for r in c["files"]}
manifest=json.loads(originals["ROG_MANIFEST.json"]);outer=json.loads(originals["ROG_RESULT.json"])
assert manifest["schema"]=="hepta-j2-cold-rog-output-manifest-v1" and outer["schema"]=="hepta-j2-cold-rog-run-v1"
assert manifest["result"]==c["files"][0] and manifest["route"]==outer["route"]==r["route"]
assert manifest["owning_task"]==r["owning_task"] and manifest["run_nonce"]==r["run_nonce"] and outer["envelope"]==r["envelope"]
files=c["files"]+manifest["files"]
assert len(files)==9 and len({x["path"] for x in files})==9 and {x["path"] for x in files}==allowed
assert all(type(x["bytes"]) is int and 0<=x["bytes"]<=4194304 for x in files)
for x in manifest["files"]:originals[x["path"]]=read(root/x["path"],x)
for x in files:assert pin(originals[x["path"]])=={k:x[k] for k in ("bytes","sha256","git_blob")}
header={"schema":c["schema"],"route_index":i,"route":r["route"],"source_root":str(root),"cold_native_request":r["cold_native_request"],"files":[{"path":x["path"],**pin(originals[x["path"]])} for x in files]}
head=(json.dumps(header,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
frame=b"HEPTA-J2-ORIGINALS-V1\n"+len(head).to_bytes(8,"little")+head+b"".join(originals[r["path"]] for r in files)
assert len(frame)<=16777216
packed=zlib.compress(frame,9);assert zlib.decompress(packed)==frame
encoded=base64.b64encode(packed)
out=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r24-j2-cold-lossless-route"+str(i).zfill(2)+"-"+sys.argv[1][:16])
assert out.parent.resolve(strict=True)==out.parent and not out.exists()
os.umask(0o077);out.mkdir(mode=0o700)
def write(name,b):
 p=out/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {"path":str(p),**pin(b)}
chunks=[write("chunk-"+str(j//60000).zfill(4)+".b64",encoded[j:j+60000]) for j in range(0,len(encoded),60000)]
for r in files:assert read(root/r["path"],r)==originals[r["path"]]
r={"schema":c["schema"],"status":"LOSSLESS_TRANSPORT_READY","route_index":i,"source_files":header["files"],"frame":pin(frame),"zlib":pin(packed),"base64":pin(encoded),"chunks":chunks,"all_original_sources_unchanged":True,"native_zlib_roundtrip_equal":True,"scientific_runs":0,"source_or_registration_changes":0,"git_ref_changes":0,"wall_seconds":time.monotonic()-START}
receipt=write("RECEIPT.json",(json.dumps(r,sort_keys=True,indent=2)+"\n").encode("ascii"))
print(json.dumps({"status":r["status"],"route_index":i,"root":str(out),"receipt":receipt,"packed_bytes":len(packed),"chunks":len(chunks)},sort_keys=True),flush=True)
