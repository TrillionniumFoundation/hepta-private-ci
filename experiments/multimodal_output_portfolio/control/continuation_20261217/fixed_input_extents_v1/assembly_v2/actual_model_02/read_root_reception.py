import hashlib,json,pathlib
root=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"model_full_packet.json").read_text()); checks=[]
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def git(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
files={f["path"]:f for f in d["files"]}
for f in d["files"]:
    b=f["content"].encode()
    ck(f["path"]+" bytes",len(b)==f["bytes"])
    ck(f["path"]+" sha256",hashlib.sha256(b).hexdigest()==f["sha256"])
    ck(f["path"]+" git",git(b)==f["git_blob"])
orig=[f for f in d["files"] if f["path"].startswith("originals/")]
ck("all43 originals",len(orig)==43)
ck("all664129 original bytes",sum(f["bytes"] for f in orig)==664129)
receipt=json.loads(files["originals/receipt.json"]["content"]); api=json.loads(d["model_api_original"])
status=json.loads(d["assembly_status_original"])
ck("normal terminal success",status["job_id"]=="1a28ad27e26-774e-64ad" and status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and status["output_durable"])
ck("all stdout exact",status["log_bytes"]["stdout"]["stored"]==files["originals/receipt.json"]["bytes"] and status["log_bytes"]["stderr"]["stored"]==0)
ck("whole result",receipt["complete"] and receipt["full_model_verified"] and receipt["complete_object_bytes"]==1525810627)
ids=[]; prefix=0
for expected in api["siblings"]:
    o=next(x for x in receipt["objects"] if x["relative_path"]==expected["rfilename"])
    name="originals/"+o["record_path"]; f=files[name]; rec=json.loads(f["content"])
    ck(name+" receipt identity",all(f[k]==o["record_identity"][k] for k in ("bytes","sha256","git_blob")))
    ck(name+" result completeness",rec["complete"] and rec["full_original_identity_matched"] and rec["independent_final_disk_hash_verified"])
    final=rec["final_disk_identity"]
    ck(name+" actual publisher identity",final["bytes"]==expected["size"] and (final["sha256"]==expected["lfs"]["sha256"] if "lfs" in expected else final["git_blob"]==expected["blobId"]))
    ck(name+" final before after stat",final["stat_before"]==final["stat_after"])
    ck(name+" summary identity",final==o["final_disk_identity"])
    cursor=0
    for j,p in enumerate(rec["ordered_provenance"]):
        ck(name+" contiguous "+str(j),p["first"]==cursor and p["last"]>=cursor)
        n=p["last"]-p["first"]+1
        ck(name+" full piece identity "+str(j),p["independent_input_disk_identity"]["bytes"]==n)
        cursor=p["last"]+1
        if p["kind"] in ("completed_extent","recovered_extent"):
            ids.append(p["id"])
            if p["kind"]=="recovered_extent":
                replacement=p["replacement"]
                ck("explicit e052 recovery identity",p["id"]=="e052" and replacement["old_partial_bytes_not_reused"]==7340032 and replacement["original_failed_phase_not_rewritten"] and replacement["recovery_receipt_identity"]["git_blob"]==files["originals/recovery_e052.receipt.original.json"]["git_blob"])
        else:
            ck("only actual original prefix",p["kind"]=="verified_existing_prefix" and p["id"]=="p_model_weight" and p["first"]==0 and p["last"]==524178766)
            prefix+=1
    ck(name+" final coverage",cursor==expected["size"])
ck("133 new extent identities",len(ids)==133 and len(set(ids))==133 and set(ids)=={"e"+str(i).zfill(3) for i in range(133)})
ck("one original model prefix",prefix==1)
for i in range(1,10):
    s=json.loads(files["originals/phase_"+str(i).zfill(2)+".status.original.json"]["content"])
    p=files["originals/phase_"+str(i).zfill(2)+".receipt.original.json"]
    ck("phase original terminal "+str(i),s["output_complete"] and s["output_durable"] and s["exit_code"]==(2 if i==4 else 0))
    ck("phase original fullstdout "+str(i),s["log_bytes"]["stdout"]["stored"]==p["bytes"])
ck("recovery terminal success",json.loads(files["originals/recovery_e052.status.original.json"]["content"])["exit_code"]==0)
out={"schema":"hepta.full-model-assembly.root-reception.v1","check_count":len(checks),"checks":checks,"received_originals":43,"received_original_bytes":664129,"asset_payload_bytes_downloaded_locally":0,"normal_remote_full_hash_verified":True,"model_loaded_by_this_reader":False,"candidate_execution":False}
(root/"model_full_ROOT_RECEPTION.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"passed":True,"checks":len(checks),"originals":43,"remote_verified_model_bytes":1525810627}))
