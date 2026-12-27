import json, pathlib, hashlib, os, sys
root=pathlib.Path("/tmp/wsp2a7-matched161-recovery-v2")
out=pathlib.Path("/tmp/wsp2a7-matched161-postrun-reduction-v1")
out.mkdir(parents=True,exist_ok=False)
source=sys.argv[1] if len(sys.argv)>1 else None
def prune(x,depth=0):
    if depth>=10:
        return {"type":type(x).__name__,"length":len(x) if hasattr(x,"__len__") else None}
    if isinstance(x,dict):
        if len(x)>120:
            return {"dict_count":len(x),"keys_first":list(x)[:8],"first_value":prune(next(iter(x.values())),depth+1)}
        return {k:prune(v,depth+1) for k,v in x.items()}
    if isinstance(x,list):
        if len(x)>8:
            return {"list_count":len(x),"first":prune(x[0],depth+1),"last":prune(x[-1],depth+1)}
        return [prune(v,depth+1) for v in x]
    if isinstance(x,str) and len(x)>300: return x[:300]+"...[long string]"
    return x
paths=[root/"output"/f for f in ["MIGRATION_RESULT.json","ARM_RESULT.json","RESULT.json"]]
for d in sorted((root/"output").glob("candidate_*")):
    if d.is_dir():
        for f in ["ATTEMPT.json","ROUNDED_REGION_EXACT.json","ACTUAL_MARGIN.json","INNER_DIAGNOSTIC_RESULT.json"]:
            paths.append(d/f)
paths.append(root/"output"/"same_platform_directA3"/"RESULT.json")
records=[]
for p in paths:
    z={"path":str(p.relative_to(root))}
    if not p.exists():
        z["missing"]=True
    else:
        b=p.read_bytes()
        z.update(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
        try:z["data"]=prune(json.loads(b))
        except Exception as e:z["error"]=str(e)
    records.append(z)
inventory=[{"path":str(p.relative_to(root/"output")),"bytes":p.stat().st_size} for p in sorted((root/"output").glob("*")) if p.is_file()]
report={"scope":"read-only reduction of stored JSON; no model/DP/solver/training calls","top_output_inventory":inventory,"records":records}
p=out/"REDUCTION.json"
with p.open("x") as f:json.dump(report,f,ensure_ascii=False,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps({"status":"complete","output":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"inventory":inventory,"found_records":[{"path":x["path"],"bytes":x.get("bytes"),"missing":x.get("missing",False),"keys":list(x.get("data",{})) if isinstance(x.get("data"),dict) else []} for x in records]},sort_keys=True))
