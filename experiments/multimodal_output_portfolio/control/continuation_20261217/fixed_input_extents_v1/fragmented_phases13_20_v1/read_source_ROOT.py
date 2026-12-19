"""Independent text/hash and frozen JSON coverage review; no candidate execution."""
import base64, hashlib, json
from pathlib import Path
P=Path("/tmp/hepta-ndu-root-20261218-recovered")
p=json.loads((P/"fragmented_source_packet.json").read_bytes()); d=json.loads(p["delivery_raw"]); f=p["files"]; checks=[]
def need(v,label):
    if not v: raise AssertionError(label)
    checks.append(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
need(git(p["delivery_raw"].encode())=="5bfebcafdbf0315a4ed7cb0311cd0dc5d7baa8da","exact delivery")
for x in d["files"]:
    b=f[x["path"]].encode(); need(len(b)==x["bytes"] and sha(b)==x["sha256"] and git(b)==x["git_blob"],"complete file identity "+x["path"])
source=f["run_fragmented_phase.py"]; old=p["old_source"]; delta=json.loads(f["EXACT_DELTA.json"])
need(git(old.encode())==delta["before_git"] and git(source.encode())==delta["after_git"],"fixed delta endpoints")
forward=old
for x in delta["replacements"]:
    need(forward.count(x["before"])==1,"unique before "+x["span"]); forward=forward.replace(x["before"],x["after"],1)
need(forward==source,"full forward exact five-block delta")
inverse=source
for x in reversed(delta["replacements"]):
    need(inverse.count(x["after"])==1,"unique after "+x["span"]); inverse=inverse.replace(x["after"],x["before"],1)
need(inverse==old,"full inverse exact delta")
need(source[source.index("def need("):source.index("def transfer_part(")]==old[old.index("def need("):old.index("def transfer_part(")],"validation and frozen producer unchanged")
create=json.loads(f["CREATE_SOURCE.json"]); req=json.loads(f["PROCESS_PHASE13.json"]); binding=json.loads(f["BINDING_PHASE13.json"])
need(base64.b64decode(create["data_base64"],validate=True)==source.encode() and create["expected_version"]=="absent" and create["host"]==req["host"]=="desktop","exact source creation")
need(req["args"][:4]==["-I","-S","-B","-u"] and req["args"][4]==create["path"] and req["args"][5]==sha(source.encode()),"fixed source argv")
need(req["stdin"]==f["BINDING_PHASE13.json"] and req["args"][6]==sha(req["stdin"].encode()) and binding["phase_index"]==13,"original bound phase13 input")
need(req["timeout_seconds"]==900 and req["memory_max_bytes"]==1073741824 and req["cpu_quota_percent"]==100 and req["nice"]==5,"original normal resources")
plan=json.loads(p["plan_raw"]); intent=json.loads(f["FROZEN_INTENT.json"])
need(git(p["plan_raw"].encode())==intent["canonical_plan_git"]=="8e79b282d38ca272c06632b23b1fc5e020213cd4" and sha(p["plan_raw"].encode())==intent["canonical_plan_sha256"]==binding["plan_sha256"],"original full canonical plan")
need(intent["source_git"]==git(source.encode()) and intent["source_sha256"]==sha(source.encode()),"intent bound source")
index={e["id"]:e for e in plan["extents"]}; expected_count=[61,63,62,61,64,64,63,52]; ids=[]; totals=[]
need([x["phase_index"] for x in intent["phases"]]==list(range(13,21)),"exact eight separately bound phases")
for pos,row in enumerate(intent["phases"]):
    phase=plan["phases"][row["phase_index"]-1]; selected=[index[k] for k in phase["extent_ids"]]; parts=[]
    need(phase["phase_index"]==row["phase_index"] and phase["collection"]=="epic16" and phase["conditional_head_objects"]==[],"original phase type "+str(row["phase_index"]))
    need(row["canonical_extent_ids"]==phase["extent_ids"] and 0<len(selected)<=16 and sum(e["bytes"] for e in selected)==phase["body_bytes"]<=134217728,"whole original phase "+str(row["phase_index"]))
    for e in selected:
        cursor=e["first"]; ordinal=0
        while cursor<=e["last"]:
            size=min(2097152,e["last"]+1-cursor)
            v={k:e[k] for k in ("url","etag","last_modified","object_id","object_index","total_bytes")}
            v.update(id=e["id"]+"_p"+str(ordinal),parent_extent_id=e["id"],part_index=ordinal,first=cursor,last=cursor+size-1,bytes=size)
            parts.append(v); cursor+=size; ordinal+=1
        need(cursor==e["last"]+1 and 1<=ordinal<=4 and e["last"]-e["first"]+1==e["bytes"],"complete contiguous canonical "+e["id"])
    need(row["parts"]==parts and row["part_count"]==len(parts)==expected_count[pos],"all exact subranges "+str(row["phase_index"]))
    need(row["http_body_bytes"]==phase["body_bytes"] and row["new_payload_storage_bytes"]==2*phase["body_bytes"] and row["output_directory"]=="fragmented_phase_"+str(row["phase_index"]).zfill(2)+"_v1","exact new body/output "+str(row["phase_index"]))
    ids+=phase["extent_ids"]; totals.append({"phase":row["phase_index"],"canonical":len(selected),"parts":len(parts),"body_bytes":phase["body_bytes"]})
need(len(ids)==len(set(ids))==intent["total_canonical_extents"]==125 and ids==["e"+str(i) for i in range(181,306)],"all125 original remaining IDs exactly once")
need(sum(x["parts"] for x in totals)==intent["total_subrequests"]==490 and sum(x["body_bytes"] for x in totals)==intent["total_http_body_bytes"]==1022830242,"490 requests same original body")
need(totals[0]=={"phase":13,"canonical":16,"parts":61,"body_bytes":126308699},"exact first request")
report={"schema":"hepta.root.fragmented-phase.source-reception.v1","all_checks_passed":True,"checks_count":len(checks),"checks":checks,"source_git":git(source.encode()),"source_sha256":sha(source.encode()),"semantic_read":{"source_lines":362,"protocol_lines":81,"source_full":True,"protocol_full":True},"phases":totals,"candidate_ast_import_execution":False,"normal_H_started_by_this_reader":False,"scope":"Exact source and inverse text replacements, complete data identities and independently derived interval coverage only. No model/science or candidate Python execution. Full-video assembly adapter remains a separate uncompleted dependency; old10/11/12 failures retained."}
(P/"fragmented_source_ROOT_RECEPTION.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="checks"},ensure_ascii=False,indent=2))
