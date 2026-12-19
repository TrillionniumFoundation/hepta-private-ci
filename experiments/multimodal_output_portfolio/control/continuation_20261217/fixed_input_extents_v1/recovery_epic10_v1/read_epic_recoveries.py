import base64, hashlib, json
from pathlib import Path
root=Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"epic_recovery_root_packet.json").read_text())
checks=[]
def need(ok,label):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def ident(s):
    b=s.encode() if isinstance(s,str) else s
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
pins={"5":(21336,"b2f96300fc7a1dc96757ce5228b533b83fcd57eff01b1a4ffb6155d13fa3c54f","12935499b94fdf83827c6196e7e2815d94253340"),"11":(13702,"01494d10cf5fbf853172e788d409b272fb122c62696055879514956d5a8e5ae6","9e8f39ef751f610713b86726eb16254982cfcb47")}
for k in ("5","11"):
    s,c,r=d["source"+k],d["create"+k],d["request"+k]
    need(tuple(ident(s).values())==pins[k],"source identity "+k)
    need(base64.b64decode(c["data_base64"],validate=True)==s.encode(),"exact create bytes "+k)
    need(c["host"]==r["host"]=="desktop" and c["expected_version"]=="absent","normal create-only "+k)
    need(r["args"][:4]==["-I","-S","-B","-u"] and r["args"][4]==c["path"],"source argv "+k)
    need(r["args"][5]==pins[k][1] and r["args"][6]==ident(r["stdin"])["sha256"],"two argument hashes "+k)
    need((r["timeout_seconds"],r["memory_max_bytes"],r["cpu_quota_percent"],r["nice"])==(900,1073741824,100,5),"H resources "+k)
    need(r["env"]=={"PYTHONUNBUFFERED":"1","PYTHONDONTWRITEBYTECODE":"1"},"unchanged env "+k)
    need(r["executable"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python","frozen Python "+k)
need(ident(d["plan"])["git_blob"]=="8e79b282d38ca272c06632b23b1fc5e020213cd4" and ident(d["plan"])["sha256"]=="652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92","original full plan")
plan=json.loads(d["plan"]); by_id={v["id"]:v for v in plan["extents"]}
b=json.loads(d["binding5"]); old=json.loads(d["receipt10"]); sub=json.loads(d["subrange5"])
need(d["request5"]["stdin"]==d["binding5"],"exact binding5 stdin")
need(ident(d["receipt10"])==b["failed_receipt"],"old receipt identity")
need(ident(b["failed_status_original"])["git_blob"]=="206dbfe97007a10abe9f249620fa8a09cc4f190f","normal failed status original")
st=json.loads(b["failed_status_original"])
need(st["state"]=="failed" and st["exit_code"]==2 and st["terminal_publication_confirmed"] and st["output_complete"] and not st["timed_out"],"old true failed terminal")
ids=["e136","e139","e140","e145","e146"]
need([v["id"] for v in old["transfers"] if not v["complete"]]==ids,"exact five original failures")
need(sum(v["written_bytes"] for v in old["transfers"] if not v["complete"])==27262976,"unverified partial facts")
need(sub==b["subrange_plan"] and len(sub["parts"])==20,"exact frozen part plan")
for n,key in enumerate(ids):
    spec=by_id[key]; parts=sub["parts"][4*n:4*n+4]
    need(spec["bytes"]==8388608 and spec["collection"]=="epic16","canonical extent "+key)
    for i,p in enumerate(parts):
        need((p["id"],p["parent_extent_id"],p["part_index"])==(key+"_p"+str(i),key,i),"part identity "+p["id"])
        need(p["first"]==spec["first"]+2097152*i and p["last"]==p["first"]+2097151 and p["bytes"]==2097152,"part coverage "+p["id"])
        need(all(p[k]==spec[k] for k in ("url","etag","last_modified","object_id","object_index","total_bytes")),"publisher fields "+p["id"])
    need(parts[-1]["last"]==spec["last"],"last canonical byte "+key)
need(sum(v["bytes"] for v in sub["parts"])==41943040 and sub["new_payload_storage_bytes"]==83886080,"bounded network and storage")
o=json.loads(d["request11"]["stdin"])["observations"]
for k,v in (("retirement","fence11"),("service_status","service11"),("old_output_observation","directory11")):
    need(o[k]==d[v],"exact successor observation "+k)
need(ident(o["original_start"])["git_blob"]=="c59059a6d82a71e7c510870b7f2c913ee67bd157","old unknown launch original")
need(ident(o["retirement"])["git_blob"]=="263d3b51b42f652b5aeb23443cea6b740faec85a","future fence original")
j=json.loads(o["original_start"])["job"]; f=json.loads(o["retirement"])
need(j["id"]==f["job_id"]=="1a28ae04622-774e-650c" and j["request_digest"]==f["request_digest"],"old job digest binding")
need(f["future_original_launch_fenced"] and f["original_request_must_not_be_replayed"] and not f["current_process_quiescence_verified"] and f["historical_execution_outcome"]=="unknown","limited fence evidence")
p=plan["phases"][10]
need(p["phase_index"]==11 and p["extent_ids"]==["e%03d"%i for i in range(149,165)],"strict phase11 set")
need(sum(by_id[k]["bytes"] for k in p["extent_ids"])==p["body_bytes"]==122711454,"strict phase11 bytes")
need("phase_11_successor_01" in d["source11"] and d["request11"]["idempotency_key"]!=j["idempotency_key"],"distinct successor")
report={"schema":"hepta.epic-recoveries.root-static-reception.v1","check_count":len(checks),"checks":checks,"candidate_executed":False,"AST":False,"network_transfers":False,"source_identities":pins,"root_semantic_review":"Full363-line five recovery source and202-line successor, both complete protocols and five recovery peer; previous frozen producer review retained.","old_phase11_history":"unknown","old_phase11_cost":None,"current_process_quiescence_verified":False,"actual_result":None}
(root/"epic_recoveries_ROOT_RECEPTION.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({"checks":len(checks),"all_passed":True,"candidate_executed":False}))
