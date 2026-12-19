import hashlib,json,pathlib
p=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered/first12_bound_packet.json")
d=json.loads(p.read_text())
checks=[]
def check(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def git(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
for key,ref in (("worker_original",d["bound"]["worker"]),("api_original",d["bound"]["model_api"]),("lock_original",d["bound"]["runtime_lock"])):
    raw=d[key].encode()
    check(key+" size",len(raw)==ref["bytes"])
    check(key+" sha256",hashlib.sha256(raw).hexdigest()==ref["sha256"])
    check(key+" git",git(raw)==ref["git_blob"])
r=d["receipt_original"].encode(); b=d["bound"]["assembly"]
check("assembly receipt bytes",len(r)==b["receipt_bytes"])
check("assembly receipt sha256",hashlib.sha256(r).hexdigest()==b["receipt_sha256"])
check("assembly receipt git",git(r)==b["receipt_git_blob"])
check("normal status git",git(d["status_original"].encode())==b["status_git_blob"])
check("normal log full size",json.loads(d["status_original"])["log_bytes"]["stdout"]["stored"]==len(r))
check("no duplicate object names",len({x["relative_path"] for x in b["objects"]})==15)
check("all payload bytes",sum(x["bytes"] for x in b["objects"])==1525810627)
check("all direct checks",all(x["ok"] for x in d["bound"]["metadata_checks"]))
out={"schema":"hepta.first12.root-binding-reception.v1","checks":checks,"check_count":len(checks),"direct_identity_checks":len(d["bound"]["metadata_checks"]),"candidate_execution":False,"downloaded_model_bytes":0,"normal_assembler_did_full_disk_hashes":True}
dest=p.with_name("first12_bound_ROOT_RECEPTION.json")
dest.write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out,sort_keys=True))
