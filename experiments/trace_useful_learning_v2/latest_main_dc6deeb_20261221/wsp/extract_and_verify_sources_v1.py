import hashlib,json
from pathlib import Path
ROOT=Path("/workspace/scratch/d01ae8c518bc")
BASE=ROOT/"joint_latest_main_dc6_research_audit_v1"
delta=json.loads((ROOT/"latest-main-dc6deeb-audit-v1/inventory/research_delta.json").read_text())
known={x["path"]:x["after"] for x in delta if x.get("after",{}).get("type")=="blob"}
rows=[]
def verify(path,data):
    row=known[path]
    oid=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    assert oid==row["sha"] and len(data)==row["size"], (path,len(data),oid,row)
    return {"path":path,"bytes":len(data),"git_blob_sha1":oid,"sha256":hashlib.sha256(data).hexdigest()}
for f in sorted((BASE/"raw-fetch").glob("batch_*.json")):
    for record in json.loads(f.read_text()):
        r=record["result"];assert r["status"]=="fulfilled" and not r["value"].get("isError")
        s=r["value"]["structuredContent"];assert s["encoding"]=="utf-8"
        path=record["path"];assert s["sha"]==known[path]["sha"]
        data=s["content"].encode("utf-8");rows.append(verify(path,data))
        target=BASE/"sources"/path;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as out:out.write(data)
for x in json.loads((BASE/"FETCHED_INITIAL.json").read_text()):
    rows.append(verify(x["path"],(BASE/"sources"/x["path"]).read_bytes()))
receipt={"schema":"fixed_dc6_selected_source_readback_v1","ref":"dc6deeb06c42da6d304a80c97817fe3ef43f577a",
"repository":"TrillionniumFoundation/hepta-private-ci","source_inventory":"latest-main-dc6deeb-audit-v1/inventory/research_delta.json",
"files":sorted(rows,key=lambda x:x["path"]),"verified_count":len(rows),"verified_bytes":sum(r["bytes"] for r in rows),
"scope":"Only retrieval, byte/hash and fixed-blob checks. No scientific runner/model/gradient/compiler/test execution."}
with (BASE/"SOURCE_READBACK_V1.json").open("x") as f:json.dump(receipt,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({k:v for k,v in receipt.items() if k!="files"},indent=2))
