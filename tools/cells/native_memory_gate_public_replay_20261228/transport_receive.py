import base64, hashlib, json, pathlib, sys, time
t=time.perf_counter()
p=json.load(sys.stdin)
root=pathlib.Path(p["root"])
root.mkdir(parents=True,exist_ok=True)
published=root/"published"
published.mkdir(exist_ok=True)
records=[]
for entry in p["files"]:
    relative=pathlib.PurePosixPath(entry["path"])
    if relative.is_absolute() or ".." in relative.parts or str(relative)!=entry["path"]: raise ValueError("relative path")
    raw=base64.b64decode(entry["content"],validate=True)
    identity={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    if identity!={k:entry[k] for k in identity}: raise ValueError("sha256/size")
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob!=entry["git_blob_sha1"]: raise ValueError("git object")
    path=published/relative
    path.parent.mkdir(parents=True,exist_ok=True)
    if any(q.is_symlink() for q in [path,*path.parents]): raise ValueError("symlink")
    with path.open("xb") as stream: stream.write(raw)
    records.append({"path":entry["path"],"commit":entry["commit"],"git_blob_sha1":blob,**identity})
receipt={"schema":"hepta.native-memory-gate-public-replay.git-transport.v1","transport":"GitHub connector exact fixed-ref file bytes, checked on receiver","batch":p["batch"],"files":records,"wall_seconds":time.perf_counter()-t,"new_native_calls":0,"new_training_steps":0}
out=root/"repo/research/cell_rsi_audit_20261228/native_memory_gate_public_replay/transport"
out.mkdir(parents=True,exist_ok=True)
target=out/("batch_%02d.json"%p["batch"])
with target.open("x") as stream: json.dump(receipt,stream,indent=2,sort_keys=True);stream.write("\n")
print(json.dumps({"batch":p["batch"],"files":len(records),"bytes":sum(x["bytes"] for x in records),"receipt":str(target.relative_to(root)),"receipt_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),"wall_seconds":receipt["wall_seconds"]}))
