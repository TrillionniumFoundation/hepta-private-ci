"""ROOT pure-data reception of exact normal H texts; no candidate execution."""
import base64, hashlib, json
from pathlib import Path
root=Path("/tmp/hepta-ndu-root-20261218-recovered")
p=json.loads((root/"e052_originals.json").read_text())
checks=[]
def need(name,ok):
    checks.append({"check":name,"passed":bool(ok)})
    if not ok:
        raise ValueError(name)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def compare(name,raw,row):
    observed=ident(raw)
    for k in ("bytes","sha256","git_blob"):
        need(name+" "+k,observed[k]==row[k])
for row in p["text_files"]:
    compare(row["path"],row["content"].encode(),row)
transport=json.loads(p["small_transport"])
need("complete non-atomic transport",transport["truncated"] is False and transport["atomic_snapshot"] is False)
base="/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/recovery_e052_01/"
files={}
for item in transport["files"]:
    need("bounded complete original "+item["path"],item["eof"] is True and item["path"].startswith(base))
    raw=item["text"].encode()
    need("transport body size/hash "+item["path"],len(raw)==item["size"] and hashlib.sha256(raw).hexdigest()==item["sha256"])
    files["full_originals/"+item["path"][len(base):]]=raw
blocks=[]
for i,raw in enumerate(p["plan_pages"]):
    item=json.loads(raw)
    body=base64.b64decode(item["data_base64"],validate=True)
    need("page "+str(i),item["offset"]==i*65535 and item["next_offset"]==i*65535+len(body) and
         item["version"]=="2050:56950283:210097:1797624284023402051:1797624284195059774" and
         item["size"]==210097 and hashlib.sha256(body).hexdigest()==item["chunk_sha256"])
    blocks.append(body)
files["full_originals/plan.original.json"]=b"".join(blocks)
rows=[r for r in p["delivery"]["files"] if r["path"].startswith("full_originals/")]
need("exact 13 originals",len(files)==len(rows)==13 and set(files)=={r["path"] for r in rows})
for row in rows:
    compare(row["path"],files[row["path"]],row)
need("receipt equals complete normal stdout",files["full_originals/receipt.json"]==p["stdout_original"].encode())
need("320315 original bytes",sum(map(len,files.values()))==320315)
result={"schema":"hepta.root.e052-complete-originals.v1","passed":True,"checks_count":len(checks),
        "checks":checks,"original_files":13,"original_bytes":320315,"payload_8MiB_received":False,
        "remote_producer_payload_verification_is_not_this_reader_rehash":True,
        "candidate_model_or_science_execution":False,"raw_H_texts_retained":True}
(root/"E052_ROOT_ORIGINALS_CHECK.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checks"}))
