import pathlib,json,hashlib,os
root=pathlib.Path("/tmp/wsp2a7-matched161-recovery-v2")
def read(p):return json.loads(p.read_bytes())
def compact(x):
    if isinstance(x,dict):
        if "value" in x and "exact" in x:return x["value"]
        return {k:compact(v) for k,v in x.items() if k not in ["worlds","mapping"]}
    if isinstance(x,list):return [compact(y) for y in x]
    return x
a=read(root/"output"/"same_platform_directA3"/"RESULT.json")
m=read(root/"output"/"MIGRATION_RESULT.json")
r=read(root/"output"/"RESULT.json")
z={"A3":compact(a),"migration":compact(m),"status":r["status"],"result_sha256":hashlib.sha256((root/"output"/"RESULT.json").read_bytes()).hexdigest(),"driver_metrics":{k:r[k] for k in ["wall_seconds","children_cpu_seconds","process_cpu_seconds","peak_sampled_own_directory_bytes","all_input_and_source_pins_unchanged","finalized_BP_selection_unchanged_by_direct_A3_tail"]}}
p=pathlib.Path("/tmp/wsp2a7-matched161-postrun-reduction-v1/COMPACT_A3_MIGRATION.json")
with p.open("x") as f:json.dump(z,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(z,sort_keys=True))
print(json.dumps({"path":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}))
