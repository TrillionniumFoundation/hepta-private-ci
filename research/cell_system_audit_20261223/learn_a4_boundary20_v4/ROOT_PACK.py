import pathlib,json,hashlib,tarfile,io,stat,time
S=pathlib.Path("/home/alex/work/cell-fcf2-learn-a4-boundary-exec-v4-20261223")
R=pathlib.Path("/home/alex/work/cell-fcf2-learn-a4-boundary-result-v4-20261223")
P=pathlib.Path("/home/alex/work/cell-fcf2-learn-a4-boundary-publication-v4-20261223")
J=pathlib.Path("/home/alex/.local/state/hepta-runtime-mac-worker/jobs/1a2a5a0a460-d253-17252")
began=time.monotonic_ns()
def identity(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def check(p,sha,size=None):
 b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==sha and (size is None or len(b)==size);return b
manifest=json.loads(check(S/"SOURCE_MANIFEST_V4.json","06d350f7c1f98f113aa245297b4d05dc996fc482690e3f0b32d6e6b4998ba0b7"))
check(R/"WRAPPER_RESULT.json","75a7c88a685b00aed8efcc27902f3fca425f530762fdf16727c97c0d440be704")
check(R/"cases/RESULT.json","6a426f6df9fe1e12f916aed5b1c1e9e3258ef8c3d6a8676e1a433fff4c0d4282")
for e in manifest["files"]:check(S/e["path"],e["sha256"],e["bytes"])
records={n:json.loads((J/n).read_bytes()) for n in ["request.json","started.json","exit.json","exit.witness.json"]}
r,e,w=records["request.json"],records["exit.json"],records["exit.witness.json"]
assert all(v["job_id"]==J.name and v["launch_nonce"]==r["launch_nonce"] for v in records.values())
assert w["exit_sha256"]==hashlib.sha256((J/"exit.json").read_bytes()).hexdigest()
assert e["exit_code"]==0 and not e["cancelled"] and not e["timed_out"] and e["output_complete"] and e["output_durable"]
plan=json.loads((S/"EXECUTION_PLAN_V4.json").read_bytes());a=plan["qualification"]["args"]
a[a.index("--go-sha256")+1]="6a674f2859b9869202d2eebf8751abd46eced4aa53975c207d3a5708ae90abeb"
assert r["args"]==a and r["executable"]=="/usr/bin/python3.14" and r["cwd"]==str(S)
assert not P.exists();P.mkdir();members={};total=0;excluded=[]
def add(p,name):
 global total
 assert name not in members and p.is_file() and not p.is_symlink()
 b=p.read_bytes();assert len(b)<=16*1048576
 total+=len(b);assert total<=128*1048576 and len(members)<4096
 members[name]={"source_path":str(p),**identity(b)}
for x in manifest["files"]:add(S/x["path"],"source/"+x["path"])
for n in ["SOURCE_MANIFEST_V4.json","EXECUTION_INPUTS_V4.json","EXECUTION_PLAN_V4.json","ROOT_EXECUTION_GO_V4.json"]:add(S/n,"source/"+n)
for root,prefix in [(R,"result"),(J,"runtime/"+J.name)]:
 for p in sorted(root.rglob("*")):
  rel=p.relative_to(root)
  if any(n.startswith(".hepta-lock-") for n in rel.parts):excluded.append(str(p));continue
  assert not p.is_symlink()
  if p.is_dir():continue
  assert stat.S_ISREG(p.lstat().st_mode)
  add(p,prefix+"/"+rel.as_posix())
m={"schema":"hepta.learn.a4.boundary20.originals.v1","members":members,"files":len(members),"original_job_id":J.name,"logical_member_bytes":total,"excluded_transport_locks":excluded,"original_cases":20,"collector_new_qualification_model_native_calls":0}
mb=(json.dumps(m,sort_keys=True,indent=2)+"\n").encode();(P/"ARCHIVE_MANIFEST.json").write_bytes(mb)
archive=P/"A4_BOUNDARY20_V4_ORIGINALS.tar.gz"
with tarfile.open(archive,"w:gz") as tf:
 def put(name,b):
  i=tarfile.TarInfo(name);i.size=len(b);i.mode=0o600;i.mtime=0;tf.addfile(i,io.BytesIO(b))
 put("ARCHIVE_MANIFEST.json",mb)
 for name,x in sorted(members.items()):put(name,check(pathlib.Path(x["source_path"]),x["sha256"],x["bytes"]))
with tarfile.open(archive,"r:gz") as tf:
 all=tf.getmembers();assert len(all)==len(members)+1 and len({x.name for x in all})==len(all)
 for x in all:
  assert x.isfile();b=tf.extractfile(x).read();expected=identity(mb) if x.name=="ARCHIVE_MANIFEST.json" else members[x.name]
  assert len(b)==expected["bytes"] and hashlib.sha256(b).hexdigest()==expected["sha256"]
out={"schema":"hepta.learn.a4.boundary20.delivery.v1","status":"COLLECTED_ORIGINALS_NO_RERUN","archive":{"path":str(archive),**identity(archive.read_bytes())},"manifest":{"path":str(P/"ARCHIVE_MANIFEST.json"),**identity(mb)},"members":len(members)+1,"logical_member_bytes":total,"original_job_id":J.name,"elapsed_ns_before_delivery_write":time.monotonic_ns()-began,"new_qualification_reader_native_calls":0}
(P/"DELIVERY.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print(json.dumps(out,sort_keys=True))
