import hashlib,json,os,time
from pathlib import Path
from collections import Counter,defaultdict
ROOT=Path("/home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v2/first_qualification_v2")
START=time.monotonic()
def check():
    if time.monotonic()-START>45: raise TimeoutError("readonly diagnostic deadline")
def read(path,limit=16<<20):
    check()
    if path.is_symlink() or path.stat().st_size>limit: raise ValueError("readonly bound")
    raw=path.read_bytes()
    return raw
raw=read(ROOT/"FILE_MANIFEST.json")
mf=json.loads(raw)
items=mf["files"]
def bound_json(rel):
    raw=read(ROOT/rel)
    item=items.get(rel)
    if item and (len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]): raise ValueError("member differs:"+rel)
    return json.loads(raw)
stats={}
groups=defaultdict(lambda:{"files":0,"bytes":0})
for rel,row in items.items():
    check()
    if not rel.startswith("science/"): continue
    part=rel.split("/")
    group="arrays" if len(part)>1 and part[1]=="arrays" else "events" if len(part)>1 and part[1]=="events" else "typed_return" if rel.endswith("/RETURN.json") else "other"
    groups[group]["files"]+=1;groups[group]["bytes"]+=row["bytes"]
    stats[rel]=(ROOT/rel).stat()
events=[]
for rel in sorted(x for x in items if x.startswith("science/events/") and x.endswith(".json")):
    row=bound_json(rel);row["_path"]=rel;row["_mtime_ns"]=stats[rel].st_mtime_ns;events.append(row)
counts=Counter(x["tag"] for x in events)
before={x["data"]["id"]:x for x in events if x["tag"]=="before_call"}
after={x["data"]["id"]:x for x in events if x["tag"]=="after_call"}
operator=defaultdict(Counter)
rows=[]
for ident,event in sorted(before.items()):
    data=event["data"];name=data["name"];rel=f"science/call{ident:05d}_{name}/RETURN.json"
    directory=(ROOT/rel).parent
    row={"id":ident,"name":name,"after_call":ident in after,"return_file":rel in items,"return_directory":directory.is_dir()}
    if ident in after:
        for op,values in after[ident]["data"]["counts"]["counts"].items():
            operator[op].update(values)
        row["call_through_retention_mtime_seconds"]=(after[ident]["_mtime_ns"]-event["_mtime_ns"])/1e9
    if rel in items:
        record=bound_json(rel)
        ar=record.get("arrays",[])
        row.update(return_json_bytes=items[rel]["bytes"],array_references=len(ar),unique_array_paths=len({a["path"] for a in ar}))
        times=[stats["science/"+a["path"]].st_mtime_ns for a in ar if "science/"+a["path"] in stats]
        new=[v for v in times if v>=event["_mtime_ns"]]
        if new:
            row["first_new_array_after_before_call_mtime_seconds"]=(min(new)-event["_mtime_ns"])/1e9
            row["new_array_to_return_mtime_seconds"]=(stats[rel].st_mtime_ns-min(new))/1e9
        else:
            row["new_array_to_return_mtime_seconds"]=None
    rows.append(row)
status=Counter((x["data"]["name"],x["tag"]) for x in events if x["tag"] in ("before_call","after_call"))
fd=[x["data"] for x in events if x["tag"]=="fd_return"]
finite_errors=[r["scaled_error"] for r in fd]
last=events[-1] if events else None
summary={"schema":"full885.failed-prefix.readonly.v1","root":str(ROOT),"original_outer_manifest_sha256":hashlib.sha256(raw).hexdigest(),
"manifest_errors":mf["errors"],"total_manifest_files":len(items),"total_manifest_bytes":sum(x["bytes"] for x in items.values()),
"science_file_groups":dict(groups),"events":len(events),"contiguous_events":[x["sequence"] for x in events]==list(range(1,len(events)+1)),
"tag_counts":dict(counts),"last_events":[{k:v for k,v in x.items() if k!="_mtime_ns"} for x in events[-8:]],
"named_operations":rows,"completed_operator_counts":{k:dict(v) for k,v in operator.items()},
"fd_rows":fd,"fd_count":len(fd),"max_saved_fd_error":max(finite_errors) if finite_errors else None,
"assessment_validated":[x["data"] for x in events if x["tag"]=="assessment_validated"],
"terminal_files":{n:(ROOT/"science"/n).exists() for n in ("RESULT.json","PROCESS.json","JOURNAL_CLOSE.json","FILE_MANIFEST.json","FAILURE.json")},
"child_admission":bound_json("CHILD_ADMISSION.json"),
"mtime_scope":"Observed regular-file modification times; not CPU timing or isolated compute/persistence stopwatches. No arrays decoded.",
"scientific_imports":0,"model_calls":0,"writes_to_originals":0,"own_runtime_job":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"readonly_wall_seconds":time.monotonic()-START}
print(json.dumps(summary,sort_keys=True,allow_nan=False),flush=True)
