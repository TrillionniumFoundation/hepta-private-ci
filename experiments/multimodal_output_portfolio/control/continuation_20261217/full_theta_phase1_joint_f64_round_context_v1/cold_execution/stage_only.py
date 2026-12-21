import sys,json,hashlib,pathlib,stat,os
os.umask(0o077)
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-joint-f64-round2-cold-v1")
raw=sys.stdin.buffer.read(524289)
assert len(raw)<=524288 and len(sys.argv)==2 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
cfg=json.loads(raw)
assert cfg["schema"]=="root-f64-round2-cold-byte-only-stage.v1" and cfg["root"]==str(root)
assert root.parent.resolve()==root.parent and root.parent.is_dir() and not root.exists() and not root.is_symlink()
sources={"neural_media_codecs.py","neural_media_model.py","neural_media_tree.py","recursive_ndu_adjoint.py","neural_ndu_bridge.py","worker_helpers.py","empirical_entropic_interval.py","actual_ndu_assessment.py","shared_ndu_step.py","verify_cold_endpoints.py","round_context.py"}
expected={"source/"+n for n in sources}|{"INPUT.json","PROCESS.json","INPUT.template.json","PROCESS.template.json","inputs/PRODUCER_TERMINAL.original.json","inputs/PRODUCER_WITNESS.original.json"}
assert len(cfg["files"])==cfg["expected_files"]==17 and {r["relative"] for r in cfg["files"]}==expected
read_calls=0
read_bytes=0
def digest(b):return hashlib.sha256(b).hexdigest()
def get(p,n,h):
 global read_calls,read_bytes
 p=pathlib.Path(p);s=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==n and 0<n<=131072
 b=p.read_bytes();t=p.lstat()
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 assert len(b)==n and digest(b)==h
 read_calls+=1;read_bytes+=len(b)
 assert read_calls<=128 and read_bytes<=2097152
 return b
staged=[]
for row in cfg["files"]:
 rel=pathlib.PurePosixPath(row["relative"])
 assert not rel.is_absolute() and ".." not in rel.parts and str(rel)==row["relative"]
 assert ("content" in row)!=("origin" in row)
 b=row["content"].encode("utf-8") if "content" in row else get(row["origin"],row["bytes"],row["sha256"])
 assert 0<len(b)<=131072 and len(b)==row["bytes"] and digest(b)==row["sha256"]
 staged.append((row,b))
assert sum(len(b) for row,b in staged)==cfg["expected_bytes"]<=1048576
assert len(cfg["originals"])==3
for row in cfg["originals"]:get(row["path"],row["bytes"],row["sha256"])
data={r["relative"]:b for r,b in staged}
spec=json.loads(data["INPUT.json"]);process=json.loads(data["PROCESS.json"])
assert spec["execution_binding_complete"] is True and process["execution_binding_complete"] is True
assert spec["task_root"]==str(root) and spec["producer_actual"]["job_id"]=="1a298af1ab5-d253-3902"
assert process["actual_INPUT"]["sha256"]==digest(data["INPUT.json"])
term=json.loads(data["inputs/PRODUCER_TERMINAL.original.json"]);w=json.loads(data["inputs/PRODUCER_WITNESS.original.json"])
assert term["job_id"]==w["job_id"]==spec["producer_actual"]["job_id"] and term["launch_nonce"]==w["launch_nonce"]
assert term["exit_code"]==0 and not term["timed_out"] and not term["cancelled"] and term["output_complete"] and term["output_durable"]
assert w["exit_sha256"]==digest(data["inputs/PRODUCER_TERMINAL.original.json"])
for name,pin in spec["sources"].items():
 assert pin["path"]==str(root/"source"/name) and digest(data["source/"+name])==pin["sha256"] and len(data["source/"+name])==pin["bytes"]
root.mkdir(mode=0o700)
(root/"source").mkdir(mode=0o700)
(root/"inputs").mkdir(mode=0o700)
for row,b in staged:
 p=root/row["relative"]
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert get(p,row["bytes"],row["sha256"])==b
assert not(root/"actual_one").exists() and not(root/"tmp").exists() and not(root/"ROOT_BOOTSTRAP.json").exists()
receipt={"schema":cfg["schema"],"normal":True,"metadata_only":True,"envelope_sha256":digest(raw),"input_sha256":digest(data["INPUT.json"]),"written_files":len(staged),"written_bytes":sum(len(b) for r,b in staged),"read_calls":read_calls,"read_bytes":read_bytes,"files":[{k:v for k,v in r.items() if k!="content"} for r,b in staged],"source_model_codec_gradient_LP_execution_calls":0,"original_files_modified":False,"actual_one_absent":True}
r=(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
with (root/"ROOT_STAGE.json").open("xb") as f:f.write(r);f.flush();os.fsync(f.fileno())
print(json.dumps({"normal":True,"written_files":len(staged),"written_bytes":cfg["expected_bytes"],"receipt_sha256":digest(r),"read_calls":read_calls,"read_bytes":read_bytes}),flush=True)
