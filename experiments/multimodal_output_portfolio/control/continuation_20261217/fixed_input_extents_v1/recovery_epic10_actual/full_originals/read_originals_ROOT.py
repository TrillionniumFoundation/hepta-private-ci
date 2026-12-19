"""ROOT read-only receipt inspection; no candidate execution."""
import base64, hashlib, json
from pathlib import Path
P=Path("/tmp/hepta-ndu-root-20261218-recovered")
p=json.loads((P/"epic5_actual_packet.json").read_bytes()); d=json.loads(p["delivery_raw"])
f={k:v.encode() for k,v in p["files"]["originals"].items()}; h=p["files"]["raw_h"]; checks=[]
def need(v,label):
    if not v: raise AssertionError(label)
    checks.append(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def ident(b): return {"bytes":len(b),"git_blob":git(b),"sha256":sha(b)}
need(git(p["delivery_raw"].encode())=="e2f5bdd0ec056fa445d65c16bb49efe16ddc8074","delivery identity")
for x in d["originals"]: need(ident(f[x["path"]])=={k:x[k] for k in ("bytes","git_blob","sha256")},"whole original "+x["path"])
for x in d["raw_h"]: need(git(h[x["path"]].encode())==x["git_blob"],"raw H exact "+x["path"])
need(len(f)==40 and sum(map(len,f.values()))==469359,"all 40 complete originals")
start=json.loads((P/"epic5_actual_start.original.json").read_bytes()); status=json.loads(h["status_terminal.original.json"])
need(status["job_id"]==start["job"]["id"]==d["actual_job_id"]=="1a28af94b4c-774e-65a8","actual job")
need(start["job"]["request_digest"]==d["actual_request_digest"]=="8a276275806c3e19829d967dccf6a822b7996675d3a2f368f43acc3199df8e6e","actual start digest")
need(status["state"]=="succeeded" and status["exit_code"]==0 and all(status[k] for k in ("output_complete","output_durable","terminal_publication_confirmed")) and not any(status[k] for k in ("cancelled","timed_out","automatic_retry")),"successful durable terminal")
receipt=f["receipt.json"]; pieces=[]
for off in (0,16384,32768,49152,65536):
    r=json.loads(h["process_read_"+str(off).zfill(5)+".original.json"]); v=r["stdout"]; b=bytes.fromhex(v["bytes_hex"])
    need(r["job_id"]==status["job_id"] and v["offset"]==off and v["next_offset"]==off+len(b) and v["size"]==72593 and b==receipt[off:off+len(b)] and v["eof"]==(off+len(b)==len(receipt)),"full stdout page "+str(off))
    need(r["stderr"]["size"]==0 and r["stderr"]["bytes_hex"]=="","empty stderr "+str(off)); pieces.append(b)
need(b"".join(pieces)==receipt and status["log_bytes"]["stdout"]["stored"]==72593,"stdout exactly receipt")
seen={}; prefix="/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/recovery_epic10_01/"
for label in ("epic10_actual_small_batch1_raw.json","epic10_actual_small_batch2_raw.json","epic10_actual_small_batch3_raw.json"):
    batch=json.loads(h[label]); need(batch["truncated"] is False,"untruncated batch "+label)
    for x in batch["files"]:
        need(x["path"].startswith(prefix),"fixed H output path")
        n=x["path"][len(prefix):]; b=x["text"].encode()
        need(x["eof"] and b==f[n] and len(b)==x["size"] and sha(b)==x["sha256"],"complete normal file "+n); seen[n]=x["version"]
for n,labels in [("receipt.json",["epic10_actual_receipt_chunk0_raw.json","epic10_actual_receipt_chunk1_raw.json"]),("plan.original.json",["epic10_actual_plan_chunk0_second_raw.json","epic10_actual_plan_chunk_65535_raw.json","epic10_actual_plan_final_131070_raw.json","epic10_actual_plan_final_196605_raw.json"])]:
    offset=0; version=None
    for label in labels:
        x=json.loads(h[label]); b=base64.b64decode(x["data_base64"],validate=True)
        if version is None: version=x["version"]
        need(x["version"]==version and x["offset"]==offset and x["next_offset"]==offset+len(b) and x["size"]==len(f[n]) and sha(b)==x["chunk_sha256"] and b==f[n][offset:offset+len(b)],"immutable binary page "+label)
        offset+=len(b); need(x["eof"]==(offset==len(f[n])),"binary eof "+label)
    need(offset==len(f[n]),"whole binary file "+n); seen[n]=version
need(set(seen)==set(f),"all 40 originals normal H authenticated")
for x in d["originals"]: need(seen[x["path"]]==x["version"],"exact version "+x["path"])
r=json.loads(receipt); plan=json.loads(f["plan.original.json"]); sub=json.loads(f["subrange_plan.json"])
need(r["complete"] and r["exit_code"]==0 and r["schema"]=="hepta.fixed-inputs.epic-subrange-recovery.v1","successful recovery schema")
for field,n in [("source","source.original.py"),("producer","producer.original.py"),("helper","helper.original.py"),("binding","binding.original.json"),("plan","plan.original.json"),("prefix_receipt","prefix_receipt.original.json"),("original_failed_status","original_failed_status.json"),("original_failed_receipt","original_failed_receipt.json"),("subrange_plan","subrange_plan.json")]: need(r[field]==ident(f[n]),"exact dependency "+field)
need(len(r["evidence"])==39 and sum(x["bytes"] for x in r["evidence"])==396766 and {x["path"] for x in r["evidence"]}==set(f)-{"receipt.json"},"39 exhaustive evidence files")
for x in r["evidence"]: need(len(f[x["path"]])==x["bytes"] and sha(f[x["path"]])==x["sha256"],"evidence hash "+x["path"])
old=json.loads(f["original_failed_receipt.json"]); os=json.loads(f["original_failed_status.json"]); failed=["e136","e139","e140","e145","e146"]
need(os["state"]=="failed" and os["exit_code"]==2 and os["job_id"]=="1a28ad9a753-774e-64e0","old failed original preserved")
need([a["id"] for a in old["transfers"] if not a["complete"]]==failed==r["recovery_extent_ids"]==r["successful_extent_ids"],"exact failed subset recovered")
canonical={a["id"]:a for a in plan["extents"]}; specs={a["id"]:a for a in sub["parts"]}; parts={}
for row in r["parts"]:
    n="part_records/"+row["id"]+".json"; rec=json.loads(f[n])
    need(row["record_original_identity"]==ident(f[n]) and {k:v for k,v in row.items() if k!="record_original_identity"}==rec,"part raw original "+row["id"])
    need(all(rec[k]==v for k,v in specs[row["id"]].items()),"part frozen spec "+row["id"])
    need(rec["complete"] and rec["response_admitted"] and rec["partial_identity_verified"] and rec["request_attempts"]==1 and rec["written_bytes"]==rec["response_read_bytes"]==rec["bytes"]==2097152,"one-shot complete part "+row["id"])
    need(rec["last"]-rec["first"]+1==2097152 and rec["disk_identity"]["bytes"]==2097152 and rec["disk_identity"]["sha256"]==rec["written_prefix_sha256"],"part range and disk stream identities "+row["id"])
    a=rec["responses"][-1]; hs=a["headers"]
    need(a["status"]==206 and hs["Content-Length"]==[str(rec["bytes"])] and hs["Content-Range"]==["bytes "+str(rec["first"])+"-"+str(rec["last"])+"/"+str(rec["total_bytes"])] and hs["ETag"]==[rec["etag"]] and hs["Last-Modified"]==[rec["last_modified"]] and hs["Content-Encoding"]==[] and hs["Transfer-Encoding"]==[],"strict 206 validators "+row["id"])
    parts[row["id"]]=rec
need(len(parts)==20 and len(r["extents"])==5,"20 parts five extents")
for row in r["extents"]:
    n="extent_records/"+row["id"]+".json"; rec=json.loads(f[n]); spec=canonical[row["id"]]
    need(row["record_original_identity"]==ident(f[n]) and {k:v for k,v in row.items() if k!="record_original_identity"}==rec,"extent exact record "+row["id"])
    need(rec["canonical_spec"]==spec and rec["complete"] and rec["partial_identity_verified"] and rec["schema"]=="hepta.fixed-inputs.fragmented-extent.v1","canonical original plan "+row["id"])
    cursor=spec["first"]
    for j,a in enumerate(rec["ordered_parts"]):
        pid=row["id"]+"_p"+str(j); part=parts[pid]
        need(a["part_id"]==pid and a["first"]==cursor==part["first"] and a["last"]==part["last"] and a["independent_input_disk_identity"]==part["disk_identity"] and a["source_record_identity"]==ident(f["part_records/"+pid+".json"]),"ordered contiguous independently hashed part "+pid); cursor=a["last"]+1
    need(cursor==spec["last"]+1 and len(rec["ordered_parts"])==4 and rec["written_bytes"]==rec["disk_identity"]["bytes"]==8388608 and rec["written_prefix_sha256"]==rec["disk_identity"]["sha256"],"complete canonical byte length "+row["id"])
    need(rec["full_video_publisher_md5_pending"] and rec["no_publisher_extent_digest_claimed"],"publisher video identity still pending "+row["id"])
need(r["written_network_payload_bytes"]==r["additional_planned_body_bytes"]==41943040 and r["new_payload_storage_bytes"]==83886080,"exact actual body and stored bytes")
need(r["outer_seconds_requested"]==900 and r["shared_checkpoint_seconds"]==840 and r["per_socket_timeout_max_seconds"]==20 and r["max_network_threads"]==2 and r["network_retries"]==0,"unchanged bounds")
need(r["resources"]["memory_max"]==r["resources_after"]["memory_max"]=="1073741824" and r["resources"]["cpu_max"]==r["resources_after"]["cpu_max"]=="100000 100000","normal resource observations")
need(r["original_failed_partial_bytes_not_reused"]==27262976 and not any(r[k] for k in ("old_partial_read","old_partial_reused","old_files_modified","all_epic16_verified","science_executed","encoder_accepted")),"old partial untouched and science open")
out={"schema":"hepta.root.epic10-recovery.actual-originals-reception.v1","all_checks_passed":True,"checks_count":len(checks),"checks":checks,"delivery_git":"e2f5bdd0ec056fa445d65c16bb49efe16ddc8074","job_id":status["job_id"],"original_count":40,"original_bytes":469359,"raw_H_count":len(h),"parts":20,"complete_canonical_extents":5,"new_network_bytes":41943040,"new_payload_disk_bytes":83886080,"old_unverified_partial_bytes_not_reused":27262976,"wall_seconds":r["elapsed_seconds"],"cpu_seconds":r["cpu_seconds"],"maxrss_bytes":r["maxrss_bytes"],"full_16_video_verified":False,"scope":"Independent complete metadata bytes and normal-H immutable reads, preserving integer stat fields. ROOT did not fetch 80 MiB remote part/canonical payload; stream/disk identities are authenticated producer observations. No candidate code, model, decoder, training or RNG execution. Whole-video SHA and publisher MD5 remain required."}
(P/"epic5_actual_ROOT_RECEPTION.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in out.items() if k!="checks"},ensure_ascii=False,indent=2))
