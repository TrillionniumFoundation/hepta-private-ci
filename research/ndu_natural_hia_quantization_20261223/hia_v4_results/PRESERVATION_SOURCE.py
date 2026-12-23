import hashlib,json,os,stat,sys,zipfile
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin)
base=Path(spec["base"]);root=Path(spec["output"])
assert base.resolve()==base and root.resolve()==root and not root.exists()
def stamp(s):
    return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def read(p):
    p=Path(p);s=p.lstat();assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1
    with p.open("rb") as f:
        assert stamp(os.fstat(f.fileno()))==stamp(s);b=f.read()
        assert stamp(os.fstat(f.fileno()))==stamp(s)
    assert stamp(p.lstat())==stamp(s) and len(b)==s.st_size
    return b
def identity(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def enc(v):return (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def save(name,b):
    p=root/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open("xb") as f:
        assert f.write(b)==len(b);f.flush();os.fsync(f.fileno())
    assert read(p)==b
    return identity(b)
parts={}
for folder in sorted(base.iterdir()):
    assert folder.is_dir() and not folder.is_symlink()
    for p in sorted(folder.iterdir()):
        assert p.name not in parts
        b=read(p);got=identity(b);assert got==spec["chunk_identities"][p.name]
        parts[p.name]=b
assert set(parts)==set(spec["chunk_identities"])
root.mkdir(mode=0o700)
ids={}
for name,chunks in spec["mapping"].items():
    raw=b"".join(parts[x] for x in chunks)
    got=identity(raw)
    for k,v in spec["expected"].get(name,{}).items():assert got[k]==v,(name,k)
    ids[name]=save(name,raw)
for q in spec["queries"]:
    assert ids["queries/"+q["name"]]["sha256"]==q["sha256"]
m=json.loads(read(root/"MEASUREMENTS.original.json"))
assert m["planned_workload_complete"] and m["planned_cases"]==473 and len(m["observations"])==473
for side in ("BASELINE","CANDIDATE"):
    p=json.loads(read(root/(side+"_NATIVE_PROOF_EVIDENCE.original.json")))
    assert p["outcome"]=="proved" and p["deadline_met"] and p["validation"]["complete"] and p["validation"]["ok"]
    assert p["validation"]["unproved_obligations"]==spec["outside_profile_obligations"]
    assert p["proof_binding"]["status"]=="proved" and not p["proof_binding"]["global_safety_proved"]
    obligations=p["validation"]["obligations"]
    assert len(obligations)==5 and all(x["result"]==x["expected"] for x in obligations)
    assert [x["expected"] for x in obligations]==["sat","unsat","unsat","unsat","unsat"]
ledger=json.loads(read(root/"FULL_COST_LEDGER.original.private.json"))
scope={k:v for k,v in ledger.items() if k!="entries"}
scope["entries"]=[e for e in ledger["entries"] if e["context_id"]==ledger["context"]["id"]]
scope["global_observed_prefix_count"]=len(ledger["entries"])
scope["unattributed_entries_are_not_charged_to_this_task"]=True
scope["complete_global_ledger_retained_private"]=ids["FULL_COST_LEDGER.original.private.json"]
ids["CONTEXT_COST_LEDGER.json"]=save("CONTEXT_COST_LEDGER.json",enc(scope))
ids["PRESERVATION_FIRST_FAILURE.observed.json"]=save("PRESERVATION_FIRST_FAILURE.observed.json",enc(spec["first_preservation_failure"]))
ids["TRANSFER_NATIVE_OBSERVATIONS.private.json"]=save("TRANSFER_NATIVE_OBSERVATIONS.private.json",enc(spec["native_observations"]))
ids["PRESERVATION_SOURCE.py"]=save("PRESERVATION_SOURCE.py",spec["source"].encode())
manifest={"schema":"hia-integer-v4-complete-original-retention-v1","files":ids,"file_count":len(ids),"raw_bytes":sum(v["bytes"] for v in ids.values()),"tool_records_are_observed_JSON_renderings":True,"artifact_contents_are_original_exact_bytes":True,"no_verifier_or_sampler_or_model_reexecution":True}
manifest_raw=enc(manifest);save("MANIFEST.json",manifest_raw)
archive=root/"ORIGINALS.private.zip"
with archive.open("xb") as raw:
    with zipfile.ZipFile(raw,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(ids):z.writestr(name,read(root/name))
        z.writestr("MANIFEST.json",manifest_raw)
    raw.flush();os.fsync(raw.fileno())
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist())==len(set(z.namelist()))==len(ids)+1 and set(z.namelist())==set(ids)|{"MANIFEST.json"}
    for name in z.namelist():assert z.read(name)==read(root/name)
receipt={"schema":"hia-integer-v4-complete-original-archive-v1","passed":True,"archive":identity(read(archive)),"members":len(ids)+1,"raw_bytes":manifest["raw_bytes"]+len(manifest_raw),"all_CRC_bytes_SHA_namespace_verified":True,"manifest":identity(manifest_raw),"proofs_each":"proved","paired_cases":473,"no_scientific_reexecution":True}
save("RETENTION_RECEIPT.json",enc(receipt))
print(json.dumps(receipt,sort_keys=True))
