"""Read-only scientific evidence projection; no model imports or execution."""
from pathlib import Path
import copy,hashlib,json
HERE=Path(__file__).resolve().parent
PREFIX="research/wsp_continuation_20261226_e044/literature/looped_prefill"
def sha(raw): return hashlib.sha256(raw).hexdigest()
def pin(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":sha(raw)}
def write(name,value):
    (HERE/name).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")

protocol=json.loads((HERE/"PROTOCOL.json").read_text())
for name,expected in protocol["files"].items():
    assert pin(HERE/name)==expected,(name,"frozen source/input changed")
result=json.loads((HERE/"RESULT.json").read_text())
assert result["receipt"]["protocol_sha256"]==pin(HERE/"PROTOCOL.json")["sha256"]
assert result["status"]=="PASS" and result["receipt"]["exit_code"]==0
public=copy.deepcopy(result); removed=[]
for i,pool in enumerate(public["runtime"].get("observed_pools") or []):
    if "filepath" in pool:
        old=pool.pop("filepath");pool["filepath_basename"]=Path(old).name
        removed.append({"json_pointer":f"/runtime/observed_pools/{i}/filepath","replacement_key":"filepath_basename","original_value_sha256":sha(old.encode())})
write("RESULT.public.json",public)
write("RESULT.projection_receipt.json",{"schema":"hepta.looped-prefill-public-projection.v1",
    "original_file":"RESULT.json","original":pin(HERE/"RESULT.json"),
    "public_file":"RESULT.public.json","public":pin(HERE/"RESULT.public.json"),
    "only_changes":removed,"all_other_result_fields_unchanged":True,"additional_execution":False})
listing=json.loads(json.loads((HERE/"looped_networks.fetch.json").read_text())["structuredContent"]["content"])
by_name={x["name"]:x for x in listing};models=[]
for name in ("hanoi","checker","parity"):
    p=HERE/"upstream/new/weights/networks"/(name+".npz")
    models.append({"filename":p.name,"git_blob_sha":by_name[p.name]["sha"],**pin(p),
        "url":"https://github.com/mbzuai-oryx/LoopedWSP/blob/"+protocol["new_commit"]+"/weights/networks/"+p.name,"included_in_publication":False})
write("SOURCE_IDENTITIES.json",{"schema":"hepta.looped-prefill-source-identities.v1",
    "upstream_repository":"https://github.com/mbzuai-oryx/LoopedWSP",
    "old_commit":protocol["old_commit"],"new_commit":protocol["new_commit"],"observed_main":protocol["latest_main_observed"],
    "upstream_license":"MIT; original authors Abdelrahman Elsayed and Ahmed Heakl; license copied unmodified",
    "models":models,"frozen_protocol":pin(HERE/"PROTOCOL.json"),"original_result":pin(HERE/"RESULT.json"),
    "weights_changed_in_official_prefill_commit":False,"weights_modified_by_this_qualification":False,
    "source_during_run_unchanged":True,"upstream_new_files_changed":["weights/README.md","weights/run.py","weights/test_run.py"],
    "scope":"program resource/numerical qualification, not new WSP method or capability benchmark"})
names=[n for n in protocol["files"] if not n.endswith(".npz")]
names += ["README.zh.md","PROTOCOL.json","RESULT.public.json","RESULT.projection_receipt.json","SOURCE_IDENTITIES.json",
          "EXECUTION_TOOL_RECEIPT.json","hepta_run.diff","make_publication.py","HIA_INDEPENDENT_STATIC_REVIEW.json"]
write("PUBLICATION_MANIFEST.json",{"schema":"hepta.looped-prefill-publication.v1","target_prefix":PREFIX,
    "files":[{"path":n,**pin(HERE/n)} for n in sorted(names)],
    "omitted":"NPZ weights, full tool responses, absolute dynamic-library path and local publishing map",
    "source_protocol_pins_rechecked":True,"scientific_reruns":0})
names.append("PUBLICATION_MANIFEST.json")
write("PUBLISH_MAP.json",{"schema":"hepta.source-publication-map.v1","publish_this_file":False,
    "repository":"TrillionniumFoundation/hepta-private-ci","target_prefix":PREFIX,
    "files":[{"local":str(HERE/n),"path":PREFIX+"/"+n,**pin(HERE/n),"encoding":"utf-8"} for n in sorted(names)]})
print(json.dumps({"files":len(names),"total_bytes":sum(pin(HERE/n)["bytes"] for n in names),
                  "map":"PUBLISH_MAP.json","protocol_unchanged":True,"original_result_unchanged":True}))
