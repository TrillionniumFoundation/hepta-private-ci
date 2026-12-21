"""ROOT metadata reception only; no scientific program is imported or rerun."""
import hashlib,json,pathlib
root=pathlib.Path(__file__).resolve().parent
checks=0
def need(x):
 global checks
 checks+=1
 if not x: raise AssertionError("ROOT metadata reception check "+str(checks))
def read(name):
 b=(root/name).read_bytes()
 return b,json.loads(b)
def pin(name,b):
 return {"name":name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def unwrap(o):
 if o.get("structuredContent") is not None: return o["structuredContent"]
 return json.loads(o["content"][0]["text"])
ib,i=read("ROOT_NORMAL_RECEPTION_INPUT.json")
tb,t=read(i["original_terminal_file"]); state=unwrap(t)
need(t["isError"] is False)
need(state["job_id"]=="1a295cea58c-d253-1254" and state["exit_code"]==0 and state["state"]=="succeeded")
need(all(state[x] is True for x in ("output_complete","output_durable","terminal_publication_confirmed")))
need(all(state[x] is False for x in ("timed_out","cancelled","automatic_retry")))
need(all(state["log_synced"].values()) and not any(state["log_truncated"].values()))
pb,p=read(i["publication_terminal_file"]); ps=unwrap(p)
need(p["isError"] is False and ps["exit_code"]==0 and ps["state"]=="succeeded")
need(all(ps[x] is True for x in ("output_complete","output_durable","terminal_publication_confirmed")))
need(not any(ps[x] for x in ("timed_out","cancelled","automatic_retry")))
objects={}; records=[]
for f in i["files"]:
 rel=f["local_relative_path"]
 need(not rel.startswith("/") and ".." not in pathlib.PurePosixPath(rel).parts)
 b,obj=read(rel); rec=pin(rel,b)
 need(all(rec[k]==f[k] for k in ("bytes","sha256","git_blob")))
 objects[rel]=obj; records.append(rec)
need(len(records)==8 and len(i["data_git_fullfetch_complete"])==8)
need(all(x["status"]=="fulfilled" for x in i["data_git_fullfetch_complete"]))
m=objects["actual_one/MANIFEST.json"]; r=objects["actual_one/RESULT.json"]
need(m["normal"] is True and m["publication_complete"] is True and m["input_sha256"]==i["expected_receiver_input_sha256"])
need(len(m["files"])==6 and len({x["name"] for x in m["files"]})==6)
for f in m["files"]:
 rec=next(x for x in records if x["name"]=="actual_one/"+f["name"])
 need(all(rec[k]==f[k] for k in ("bytes","sha256")))
need(r["normal"] is True and r["input_sha256"]==i["expected_receiver_input_sha256"])
need(r["receiver_source"]["sha256"]==i["expected_receiver_source_sha256"])
need(len(r["complete_detail_reports"])==5)
for f in r["complete_detail_reports"]:
 need(f in m["files"])
need(sum(r["check_components"].values())==r["independent_checks"]==25774308)
need(r["restoration_status"]=="NO_ACCEPTED_RESTORATION_DIRECTION" and r["selected_restoration_label"] is None and r["thetaF_label"] is None)
for name in ("ADMISSION.json","PARAMETERS.json","MEDIA.json","RATIONAL_AND_QUALITY.json","STRUCTURE_AND_DECISION.json"):
 need(objects["actual_one/"+name]["normal"] is True)
d=objects["actual_one/STRUCTURE_AND_DECISION.json"]["training_decision"]
need(all(d[k]==r[k] for k in ("restoration_status","selected_restoration_label","thetaF_label")))
out={"schema":"ROOT-complete-independent-L2-reception.v1","normal":True,
"original_job_id":state["job_id"],"normal_terminal_original":pin(i["original_terminal_file"],tb),
"normal_publication_terminal_original":pin(i["publication_terminal_file"],pb),
"complete_data_publication":{"head":i["publication"]["head"],"tree":i["publication"]["tree"],"parent":i["publication"]["parent"],"normal_nonforce_publication_reported":True,"complete_blob_content_independently_fetched":True},
"complete_files":records,"receiver_data_files":7,"receiver_data_bytes":sum(x["bytes"] for x in records if x["name"].startswith("actual_one/")),
"input_sha256":r["input_sha256"],"receiver_source":r["receiver_source"],"independent_receiver_checks":r["independent_checks"],"check_components":r["check_components"],
"actual_runtime":r["actual_runtime"],"cpu_seconds":r["cpu_seconds"],"wall_seconds":r["wall_seconds"],"peak_rss_bytes":r["peak_rss_bytes"],
"restoration_status":r["restoration_status"],"selected_restoration_label":None,"thetaF_label":None,
"scope":r["scope"],"ROOT_new_model_solver_codec_calls":0,"ROOT_metadata_checks":checks,
"originals_preserved":True,"reception_input":pin("ROOT_NORMAL_RECEPTION_INPUT.json",ib),
"transport_history":{"data_publication_v1":"failed before tree/commit/ref mutation because original alternate object database was not transitive; unchanged cap preserved","data_publication_v2":"normal, all643 required direct objects present via three existing authorized object databases; no experiment rerun"}}
raw=(json.dumps(out,sort_keys=True,indent=2)+"\n").encode()
destination=root/"ROOT_NORMAL.json"
with destination.open("xb") as f: f.write(raw)
need(destination.read_bytes()==raw)
print(json.dumps({"normal":True,"receipt":pin("ROOT_NORMAL.json",raw),"root_metadata_checks":checks,"data_files":7,"data_bytes":out["receiver_data_bytes"],"independent_receiver_checks":r["independent_checks"]}))
