import hashlib,json,time
from pathlib import Path
BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1")
OUT=BASE/"diagnostics";OUT.mkdir(exist_ok=True)
TARGET=str(BASE/"target-linux-rust196")
JOB="1a29be4cebb-d253-7a46"
manifest=Path("/home/qian-qi/.local/state/manual-cleanup-795c-rog/closed-independent-validations344-manifest.json")
terminal=manifest.with_name("independent-validations344-terminal.json")
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
assert sha(manifest)=="859c74f11ed522a9adc5140f14caf1a2ae22fb21defaee3f79990925eac68949"
assert sha(terminal)=="f71311441c74540ff2a44b7131126cc46ab3a5c5ff377d41b203ad32388e2c48"
m=json.loads(manifest.read_text());t=json.loads(terminal.read_text())
matches=[]
def relevant(s):
    return isinstance(s,str) and (s==TARGET or s.startswith(TARGET+"/") or s==JOB)
def walk(x,path):
    if isinstance(x,list):
        for i,v in enumerate(x):walk(v,path+"["+str(i)+"]")
    elif isinstance(x,dict):
        fields={k:v for k,v in x.items() if not isinstance(v,(dict,list))}
        if any(relevant(v) for v in fields.values()):
            matches.append({"json_path":path,"fields":fields,"nested_field_names":[k for k,v in x.items() if isinstance(v,(dict,list))]})
        for k,v in x.items():
            if relevant(k):
                matches.append({"json_path":path,"matching_key":k,"value":v})
            elif isinstance(v,(dict,list)):walk(v,path+"."+k)
    elif relevant(x):matches.append({"json_path":path,"value":x})
walk(m,"$")
target_roots=[]
if isinstance(m,list):
    for i,row in enumerate(m):
        if isinstance(row,dict) and relevant(row.get("root")):
            values=row.get("files",[])
            if isinstance(values,dict):
                workers=[{"file_key":k,"record":v} for k,v in values.items() if "codex_hepta_infer_worker_host-" in k or "codex_hepta_infer_worker_host-" in json.dumps(v)]
            else:
                workers=[v for v in values if "codex_hepta_infer_worker_host-" in json.dumps(v)]
            target_roots.append({"json_path":"$["+str(i)+"]","root":row["root"],
                "root_scalar_fields":{k:v for k,v in row.items() if not isinstance(v,(dict,list))},
                "files_container_type":type(values).__name__,"files_record_count":len(values),
                "worker_image_and_depfile_records":workers})
related_jobs=[j for j in t.get("jobs",[]) if j.get("id")==JOB]
result={"schema":"job_scoped_retirement_metadata_extract_v2","job_id":JOB,"target":TARGET,
"manifest_identity":{"path":str(manifest),"bytes":manifest.stat().st_size,"sha256":sha(manifest)},
"terminal_identity":{"path":str(terminal),"bytes":terminal.stat().st_size,"sha256":sha(terminal)},
"terminal_metadata":{"time":t.get("time"),"reason":t.get("reason")},
"related_terminal_jobs":related_jobs,
"manifest_top_keys":list(m) if isinstance(m,dict) else None,
"manifest_top_metadata":{k:v for k,v in m.items() if not isinstance(v,(dict,list)) and (not isinstance(v,str) or len(v)<2000)} if isinstance(m,dict) else None,
"matching_records":matches,"target_roots":target_roots,
"scope":"Only this job/target records are extracted. Raw other-job records are not copied. Author claims and temporal adjacency are distinguished from a verified cancelling-action record.",
"observed_unix_s":time.time()}
p=OUT/"RETIREMENT_METADATA_EXTRACT_V2.json"
with p.open("x") as f:json.dump(result,f,indent=2);f.write("\n")
worker=[r for r in matches if "codex_hepta_infer_worker_host-" in json.dumps(r)]
print(json.dumps({"output":str(p),"bytes":p.stat().st_size,"sha256":sha(p),
"manifest_top_keys":result["manifest_top_keys"],"manifest_top_metadata":result["manifest_top_metadata"],
"matching_record_count":len(matches),"related_job_records":related_jobs,
"worker_image_records":worker[:10],"target_roots":target_roots,"first_matching_records":matches[:2]},indent=2),flush=True)
