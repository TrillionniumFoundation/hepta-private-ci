import json,sys,hashlib
from pathlib import Path
p=Path(sys.argv[1]);r=p/"public_review";q=json.loads((r/"results/QUALIFICATION.json").read_text());n=q["normal"];c=n["controller"];res=q["resumed"]
out={"normal":{k:n[k] for k in ("planning_work","generation_interval","generation_gap","meter","storage","serialized_snapshot_bytes")},
"controller":{k:c[k] for k in ("setup","setup_fee_ticks","slot_fee_ticks","terminal_debit_ticks","cleanup")},
"crash":{k:q["crash"][k] for k in ("meter","local_pending","actual_returned_frontiers")},
"resume":{k:res[k] for k in ("meter","stale_rejection","forbidden_attempts","storage","serialized_snapshot_bytes")},"native":{}}
out["controller"]["first_slots"]=c["slots"][:2];out["controller"]["last_slot"]=c["slots"][-1]
for name in ("normal","crash","resumed"):
 v=q[name];out[name+"_admission"]={"count":len(v["admission_observations"]),"first":v["admission_observations"][0] if v["admission_observations"] else None}
out["events"]={"first":n["owner"]["events"][:6],"last":n["owner"]["events"][-6:]}
out["dispatch_operation"]=next(x for x in n["owner"]["operations"] if x["ticket"]["action"]=="dispatch")
for d in ("native_normal","crash/native","native_failed"):
 out["native"][d]={}
 for name in ("input.tsv","stdout.tsv","NATIVE_RECEIPT.json"):
  raw=(r/"results"/d/name).read_bytes()
  out["native"][d][name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
    "head":raw.decode("ascii").splitlines()[:8] if name.endswith(".tsv") else json.loads(raw)}
print(json.dumps(out,sort_keys=True))
