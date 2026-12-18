"""Verify retained transfer metadata and bind actual assembly inputs; no payload/science execution."""
import hashlib, json
from pathlib import Path
root=Path("/tmp/hepta-ndu-root-20261218-recovered")
p=json.loads((root/"assembly_model_binding_packet.json").read_text())
b=json.loads(p["binding_raw"]); plan=json.loads(p["plan_raw"]); checks=[]; chosen={}
def need(name,ok):
    checks.append({"check":name,"passed":bool(ok)})
    if not ok: raise ValueError(name)
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
specs={x["id"]:x for x in plan["extents"]}
for o, bound in zip(p["phase_originals"],b["phases"]):
    raw=o["raw"].encode(); r=json.loads(raw); s=json.loads(bound["terminal_status_original"])
    need("original receipt "+str(o["phase_index"]),identity(raw)==bound["receipt"])
    need("phase terminal "+str(o["phase_index"]),s["job_id"]==bound["job_id"] and s["output_complete"] and
         s["output_durable"] and s["terminal_publication_confirmed"] and not s["timed_out"] and not s["cancelled"])
    need("ordered requested extents "+str(o["phase_index"]),[x["id"] for x in r["transfers"]]==plan["phases"][o["phase_index"]-1]["extent_ids"])
    for row in r["transfers"]:
        if row["id"]=="e052":
            need("only original failed e052",o["phase_index"]==4 and s["state"]=="failed" and s["exit_code"]==2 and
                 not row["complete"] and not row["partial_identity_verified"] and row["written_bytes"]==7340032)
            continue
        need("unique "+row["id"],row["id"] not in chosen)
        chosen[row["id"]]=row
rec=json.loads(p["recovery_raw"])
need("complete original recovery",identity(p["recovery_raw"].encode())==b["recovery"]["receipt"] and
     rec["complete"] and rec["exit_code"]==0 and rec["successful_extent_ids"]==["e052"] and
     rec["old_partial_read"] is False and rec["old_partial_reused"] is False)
rs=json.loads(b["recovery"]["terminal_status_original"])
need("actual recovery terminal",rs["job_id"]==b["recovery"]["job_id"] and rs["state"]=="succeeded" and rs["exit_code"]==0 and rs["output_complete"] and rs["output_durable"])
chosen["e052"]=rec["transfers"][0]
for key,row in chosen.items():
    spec=specs[key]; response=row["responses"][-1]; h=response["headers"]
    need("full spec "+key,all(row[k]==v for k,v in spec.items()))
    need("complete count "+key,row["complete"] and row["partial_identity_verified"] and
         row["written_bytes"]==row["response_read_bytes"]==spec["bytes"]==row["disk_identity"]["bytes"])
    need("identity headers "+key,h["Content-Length"]==[str(spec["bytes"])] and h["Content-Encoding"] in ([],["identity"]) and not h["Transfer-Encoding"])
    if spec["method"]=="range_get":
        need("exact range "+key,response["status"]==206 and h["Content-Range"]==["bytes %d-%d/%d"%(spec["first"],spec["last"],spec["total_bytes"])] and h["ETag"]==[row["request_headers"]["If-Match"]])
    else: need("full small GET "+key,response["status"]==200 and not h["Content-Range"])
need("133 complete canonical model extents",set(chosen)=={k for k,v in specs.items() if v["collection"]=="model"} and len(chosen)==133)
prefixes={x["id"]:x for x in plan["prefixes"]}; objects=[o for o in plan["objects"] if o["collection"]=="model"]
for obj in objects:
    cursor=prefixes[obj["prefix_id"]]["bytes"] if obj["prefix_id"] else 0
    for key in obj["extent_ids"]:
        spec=specs[key]; need("ordered object piece "+key,spec["first"]==cursor); cursor=spec["last"]+1
    need("complete object coverage "+obj["id"],cursor==obj["bytes"])
need("15 objects unchanged",len(objects)==15 and sum(x["bytes"] for x in objects)==1525810627)
raw=p["binding_raw"].encode(); need("bounded actual binding",len(raw)<=65536 and b"REQUIRES_" not in raw)
(root/"ASSEMBLY_MODEL_BOUND.json").write_bytes(raw)
result={"schema":"hepta.root.actual-model-assembly-binding.v1","passed":True,"binding":identity(raw),
        "checks_count":len(checks),"checks":checks,"metadata_only":True,"payload_rehashed_by_this_reader":False,
        "full_model_assembled":False,"candidate_or_scientific_execution":False}
(root/"ASSEMBLY_MODEL_BOUND_CHECK.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checks"}))
