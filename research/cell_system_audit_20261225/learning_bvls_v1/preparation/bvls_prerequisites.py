import json, pathlib, hashlib, os, stat, sys, time
CP = {"path":"/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-formal-preparation-20261223-v4/EXECUTION_INPUTS_B2_V4.json","bytes":8231,"sha256":"ddd6bfbc36e32c987df8569113fb686c5cdfd85be6234448c1d1fc52b6d88abb"}
def read(p):
    path=pathlib.Path(p["path"])
    for ancestor in (path, *path.parents):
        if ancestor.is_symlink(): raise ValueError("alias ancestor: "+str(ancestor))
    before=path.stat()
    if not stat.S_ISREG(before.st_mode): raise ValueError("not regular")
    h=hashlib.sha256()
    with path.open("rb") as f:
        while b:=f.read(1048576): h.update(b)
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns): raise ValueError("changed during hash")
    if before.st_size!=p["bytes"] or h.hexdigest()!=p["sha256"]: raise ValueError("pin mismatch")
    return {"path":str(path),"bytes":before.st_size,"sha256":h.hexdigest(),"nlink":before.st_nlink}
read(CP)
config=json.loads(pathlib.Path(CP["path"]).read_text())
read(config["source_manifest"])
manifest=json.loads(pathlib.Path(config["source_manifest"]["path"]).read_text())
pins=[{"path":str(pathlib.Path(config["source_root"])/r["path"]),"bytes":r["bytes"],"sha256":r["sha256"]} for r in manifest["files"]]
for key in ("a2_binary","a2_capacity_admission","a2_parent_qualification","a2_qualification","a2_source_manifest","baseline_dependencies","python","runtime_owner_contract"):
    pins.append(config[key])
pins+=list(config["encoding_files"].values())+list(config["libraries"].values())
dependency=config["baseline_dependencies"]
read(dependency)
deps=json.loads(pathlib.Path(dependency["path"]).read_text())
for p in deps["installed_packages"]:
    pins.append({"path":p["manifest_path"],"bytes":p["manifest_bytes"],"sha256":p["manifest_sha256"]})
pins.append({k:deps["autograd_wheel"][k] for k in ("path","bytes","sha256")})
seen=set(); rows=[]
for p in pins:
    if p["path"] in seen: continue
    seen.add(p["path"])
    try: rows.append({"status":"PIN_MATCH",**read(p)})
    except Exception as e: rows.append({"status":"REFUSED","expected":p,"error":type(e).__name__+": "+str(e)})
out={"schema":"hepta.root.bvls-prerequisites.v1","actual_checked_ns":time.time_ns(),"input_pin":CP,"source_member_count":len(manifest["files"]),"matched":sum(r["status"]=="PIN_MATCH" for r in rows),"refused":sum(r["status"]=="REFUSED" for r in rows),"rows":rows,"scientific_module_imports":0,"native_or_Reader_calls":0,"task_rows_read":0,"E_reads":0,"old_results_rewritten":False}
print(json.dumps(out,sort_keys=True))
sys.exit(0 if out["refused"]==0 else 1)

