"""Read-only safe schema inspection of retained Torch numeric packets."""
from pathlib import Path
import hashlib,json,os
import torch
ROOT=Path("/home/qq/HeptaRuntimeTasks/ndu-joint-gate-qualification-f5db-ai395-v1")
OUT=ROOT/"output"
manifest=json.loads((OUT/"ALL_FILES.json").read_bytes())
def describe(value, path=""):
    if isinstance(value,torch.Tensor):
        return {"type":"tensor","shape":list(value.shape),"dtype":str(value.dtype),"requires_grad":value.requires_grad}
    if isinstance(value,dict):
        if not all(isinstance(k,str) for k in value): raise ValueError("non-string retained dictionary key")
        forbidden={"model","optimizer","state_dict","model_state_dict","optimizer_state_dict","param_groups","exp_avg","exp_avg_sq"}
        if forbidden.intersection(value) or any(k.endswith(".weight") or k.endswith(".bias") for k in value):
            raise ValueError("checkpoint-like keys in "+path)
        return {"type":"dict","fields":{k:describe(v,path+"/"+k) for k,v in sorted(value.items())}}
    if isinstance(value,(list,tuple)):
        return {"type":type(value).__name__,"items":[describe(v,path+"/"+str(i)) for i,v in enumerate(value)]}
    if value is None or type(value) in (str,int,float,bool):
        return {"type":type(value).__name__}
    raise ValueError("unregistered object type in "+path+": "+str(type(value)))
rows=[];groups={}
for name,row in manifest["files"].items():
    if Path(name).suffix==".pt":
        p=OUT/name
        if hashlib.sha256(p.read_bytes()).hexdigest()!=row["sha256"]: raise ValueError("hash mismatch")
        value=torch.load(p,map_location="cpu",weights_only=True)
        schema=describe(value)
        identity=hashlib.sha256(json.dumps(schema,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        key=Path(name).name+":"+identity
        group=groups.setdefault(key,{"basename":Path(name).name,"schema_sha256":identity,"schema":schema,"count":0,"bytes":0})
        group["count"]+=1;group["bytes"]+=row["bytes"]
        rows.append({"path":name,"bytes":row["bytes"],"sha256":row["sha256"],"schema_sha256":identity})
report={"schema":"hepta.retained-numeric-packet-schema-inspection.v1","safe_loader":"torch.load(map_location=cpu, weights_only=True)","torch":torch.__version__,"files":rows,"schema_groups":list(groups.values()),"total_pt_files":len(rows),"total_pt_bytes":sum(x["bytes"] for x in rows),"new_neural_forwards":0,"new_optimizer_updates":0,"tensor_values_printed":False,"checkpoint_key_scan_passed":True}
with (ROOT/"PT_SCHEMA_INSPECTION.json").open("x") as f:
    json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps({k:v for k,v in report.items() if k!="files"},sort_keys=True))
