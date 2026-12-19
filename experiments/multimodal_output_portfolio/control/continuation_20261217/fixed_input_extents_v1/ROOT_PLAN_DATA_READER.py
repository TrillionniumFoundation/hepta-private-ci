"""Independent data-only checks of the complete frozen extent plan and request."""
import hashlib,json
from pathlib import Path
root=Path("/dev/shm/hepta-ndu-root-reception-20261218")
x=json.loads((root/"prefix_packet.json").read_bytes())
p=json.loads(x["plan"]); request=json.loads(x["request"]); create=json.loads(x["create"])
api=json.loads(x["model_api"]); old_model=json.loads(x["old_model"])
old_epic=json.loads(x["old_epic"]); manifest=json.loads(x["manifest"]); ranged=json.loads(x["range"])
checks=[]
def need(ok,name):
    checks.append({"name":name,"passed":bool(ok)})
    if not ok: raise ValueError(name)
def sha(t): return hashlib.sha256(t.encode()).hexdigest()
def git(t):
    b=t.encode(); return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
for key,size,digest,blob in (
 ("source",13967,"484041e65ceb4041520db47c1ad9702ca9a04310ebf58e650042e56fc12a1a3f","00c38d913aff9cf39e6936eda758a31853380fae"),
 ("plan",210097,"652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92","8e79b282d38ca272c06632b23b1fc5e020213cd4"),
 ("old_model",7696,"a196f5f75f76b41c97443fe617361a88816967f87503679d19506c5120568b7c","7863a1b4d00d39fb1cfee3ef29f1364af3017adf"),
 ("old_epic",24232,"822167321e780ce251381930de76dffa617543d2381b39f5d8b870856adca217","d29af904bd008db3aaa2511e8a8eac1398720504"),
 ("model_api",6684,"b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b","666e56891299a6b1e8bda3674c1d46bca97e3237"),
 ("manifest",37741,"0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed","da04c042773e088f0e6a4d17b158d497e5c135c6"),
 ("range",20751,"d5e88f9070cf3eb992d3470499e6af85be7baaa096655db45bfedfe974cfd8e8","c14b98a584c228d16df3af459edfc75e17e5d279")):
    need(len(x[key].encode())==size and sha(x[key])==digest and git(x[key])==blob,key+" full identity")
need(create["command"]=="create" and create["content"]==x["source"] and create["path"]==
 "ssh://desktop/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/verify_prefixes.py","create-only source exact")
need(request["stdin"]==x["plan"] and request["args"][-2:]==[sha(x["source"]),sha(x["plan"])],"exact source plan arguments")
need(request["host"]=="desktop" and request["timeout_seconds"]==900 and
 request["memory_max_bytes"]==1073741824 and request["cpu_quota_percent"]==100,"explicit prefix-only resources")
need(request["executable"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python" and
 request["args"][:4]==["-I","-S","-B","-u"],"frozen isolated Python entry")
need(api["sha"]==p["model"]["revision"] and len(api["siblings"])==15 and len(manifest["selected"])==16,"fixed 31 originals")
for i,o in enumerate(p["objects"]):
    need(o["object_index"]==i,"object index "+str(i))
    if i<15:
        a=api["siblings"][i]
        ident={"kind":"sha256","sha256":a["lfs"]["sha256"]} if "lfs" in a else {"kind":"git_blob_sha1","git_blob":a["blobId"]}
        need(o["relative_path"]==a["rfilename"] and o["bytes"]==a["size"] and o["full_identity"]==ident and
          o["url"]=="https://huggingface.co/google/embeddinggemma-2/resolve/"+api["sha"]+"/"+a["rfilename"],
          "model original "+str(i))
    else:
        a=manifest["selected"][i-15]; r=old_epic["responses"][i-15]
        need(o["id"]=="epic16/"+a["id"] and o["url"]==a["original_url"]==r["original_url"] and
          o["bytes"]==r["expected_bytes"] and o["publisher_md5"]==a["publisher"]["md5"] and
          o["etag"]==r["head_headers"]["ETag"][0] and o["last_modified"]==r["head_headers"]["Last-Modified"][0],
          "EPIC original "+str(i))
need(p["objects"][7]["etag"]==ranged["weight_head"]["etag"],"actual model ETag")
prefixes={r["id"]:r for r in p["prefixes"]}; extents={r["id"]:r for r in p["extents"]}
need(len(prefixes)==10 and len(extents)==306,"unique complete plan IDs")
for q in p["prefixes"]:
    if q["object_index"]==7:
        a=old_model["assets"][7]
        need(q["bytes"]==a["streamed_bytes_before_exception"] and q["expected_sha256"]==a["streamed_sha256_before_exception"],
          "old full model prefix binding")
    else:
        a=old_epic["responses"][q["object_index"]-15]
        need(q["bytes"]==a["written_bytes"] and q["expected_sha256"]==a["observed_written_prefix_sha256"] and
          q["expected_md5"]==a["observed_written_prefix_md5"] and q["old_reported_complete"]==a["complete_verified"],
          "old EPIC prefix "+q["id"])
    need(q["first"]==0 and q["last"]+1==q["bytes"],"prefix extent "+q["id"])
used=[]
for obj in p["objects"]:
    cursor=prefixes[obj["prefix_id"]]["bytes"] if obj["prefix_id"] else 0
    for key in obj["extent_ids"]:
        e=extents[key]
        need(e["first"]==cursor and e["last"]+1-cursor==e["bytes"] and 0<e["bytes"]<=8388608 and
          e["object_index"]==obj["object_index"] and e["object_id"]==obj["id"] and e["url"]==obj["url"] and
          e["total_bytes"]==obj["bytes"] and e["etag"]==obj["etag"] and e["last_modified"]==obj["last_modified"] and
          e["expected_segment_sha256"] is None,"extent complete binding "+key)
        cursor=e["last"]+1; used.append(key)
    need(cursor==obj["bytes"],"full gap-free coverage "+obj["id"])
need(len(used)==len(set(used))==306 and set(used)==set(extents),"every planned extent once per object")
used=[]
for index,phase in enumerate(p["phases"],1):
    ids=phase["extent_ids"]
    need(phase["phase_index"]==index and 0<len(ids)<=16 and phase["extent_count"]==len(ids) and
      phase["body_bytes"]==sum(extents[k]["bytes"] for k in ids)<=134217728 and
      phase["max_network_threads"]==2 and phase["outer_seconds"]==900 and
      phase["checkpoint_seconds"]==840 and not phase["automatic_next_phase"],"bounded phase "+str(index))
    used.extend(ids)
need(len(used)==len(set(used))==306 and set(used)==set(extents),"every planned extent once per phase")
need(sum(r["bytes"] for r in prefixes.values())==1077242946 and sum(r["bytes"] for r in extents.values())==2404952457 and
 sum(r["bytes"] for r in p["objects"])==3482195403,"all exact byte totals")
need(all(r["first"]+r["written_bytes"]<=524178767 for r in ranged["transfers"] if r["written_bytes"]),
 "new failed ranges add no coverage outside older weight prefix")
need(sum(r["written_bytes"] for r in ranged["transfers"])==198065771 and
 p["prior_transfer_preparation_costs_only"]["summed_written_body_bytes_including_overlap"]==1275339475,
 "duplicate failed transfer cost retained")
need(p["new_resources"]["new_payload_storage_bytes"]==5887147860 and
 p["new_resources"]["full_file_fsize_admission_bytes"]==1488915288 and p["admission"] is False,
 "full assembled weight admission not bypassed")
result={"schema":"root-prefix-plan-data-verification-v1","passed":True,"checks":checks,"check_count":len(checks),
 "candidate_executed":False,"remote_prefixes_read":False,"remote_prefix_verification_passed":False,
 "network_phases_or_assembly_authorized_by_this_check":False}
(root/"PREFIX_PLAN_ROOT_VERIFICATION.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checks"}))

