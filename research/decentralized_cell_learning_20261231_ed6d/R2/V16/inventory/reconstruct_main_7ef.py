"""Reconstruct one frozen Git tree map from a verified base and complete ancestor reads.
Read-only source metadata; no builds, imports of repository code, or scientific runs.
"""
from pathlib import Path
from collections import defaultdict, Counter
import hashlib, json, gzip
ROOT=Path("/workspace/scratch/ed6d7ac40131/recovery")
BASE=ROOT/"chain_audit_e033_inventory"/"Hepta_e033_Full_Tree.jsonl"
RAW=ROOT/"MAIN_E033_TO_7EF_RAW.json"
OUT=ROOT/"main_7ef_inventory"
OUT.mkdir(exist_ok=True)
base_bytes=BASE.read_bytes()
base_rows=[json.loads(x) for x in base_bytes.splitlines()]
original={x["path"]:x for x in base_rows}
if len(original)!=len(base_rows): raise ValueError("duplicate base paths")
raw_bytes=RAW.read_bytes()
raw=json.loads(raw_bytes)
entries=dict(original)
responses=raw["changed_ancestor_trees"]
if len({x["path"] for x in responses})!=len(responses): raise ValueError("duplicate tree responses")
for item in sorted(responses,key=lambda x:(x["path"].count("/"),x["path"])):
    directory=item["path"]
    response=item["response"]
    if response.get("truncated") or response["sha"]!=item["sha"]:
        raise ValueError("truncated or mismatched response")
    prefix=directory+"/" if directory else ""
    old_direct=[p for p in entries if p.rpartition("/")[0]==directory]
    new_direct={prefix+x["path"] for x in response["tree"]}
    for path in old_direct:
        if path not in new_direct:
            for oldpath in list(entries):
                if oldpath==path or oldpath.startswith(path+"/"): del entries[oldpath]
    for child in response["tree"]:
        path=prefix+child["path"]
        entries[path]={"path":path,"mode":child["mode"],"type":child["type"],"sha":child["sha"]}
        if "size" in child: entries[path]["size"]=child["size"]
children=defaultdict(list)
for path,item in entries.items():
    parent=path.rpartition("/")[0]
    if parent and (parent not in entries or entries[parent]["type"]!="tree"):
        raise ValueError("missing tree parent: "+path)
    children[parent].append(item)
trees={"":raw["target_root_tree"]}
trees.update({p:x["sha"] for p,x in entries.items() if x["type"]=="tree"})
checks=[]
for path,expected in sorted(trees.items()):
    rows=children[path]
    rows=sorted(rows,key=lambda x:(x["path"].rsplit("/",1)[-1]+("/" if x["type"]=="tree" else "")).encode())
    payload=b""
    for x in rows:
        name=x["path"].rsplit("/",1)[-1]
        mode=x["mode"].lstrip("0")
        payload+=mode.encode()+b" "+name.encode()+b"\0"+bytes.fromhex(x["sha"])
    actual=hashlib.sha1(b"tree "+str(len(payload)).encode()+b"\0"+payload).hexdigest()
    checks.append({"path":path,"expected":expected,"actual":actual,"equal":actual==expected,"children":len(rows)})
bad=[x for x in checks if not x["equal"]]
if bad: raise ValueError("tree identity mismatch: "+json.dumps(bad[:3]))
delta=[]
for path in sorted(set(original)|set(entries)):
    a,b=original.get(path),entries.get(path)
    if a!=b: delta.append({"path":path,"before":a,"after":b})
blob_delta=[x for x in delta if (x["before"] or x["after"])["type"]=="blob"]
compare=raw["compare"]["files"]
if {x["path"] for x in blob_delta}!={x["filename"] for x in compare}:
    raise ValueError("compare/path delta mismatch")
for x in compare:
    if x["status"]=="removed":
        if x["filename"] in entries: raise ValueError("removed compare present")
    elif entries[x["filename"]]["sha"]!=x["sha"]: raise ValueError("compare SHA mismatch")
encoded=("".join(json.dumps(entries[p],ensure_ascii=False,separators=(",",":"))+"\n" for p in sorted(entries))).encode()
treebytes=("".join(json.dumps(x,ensure_ascii=False,separators=(",",":"))+"\n" for x in checks)).encode()
(OUT/"Hepta_7ef_Full_Tree.jsonl").write_bytes(encoded)
(OUT/"Hepta_7ef_Full_Tree.jsonl.gz").write_bytes(gzip.compress(encoded,mtime=0))
(OUT/"Hepta_7ef_Tree_Verification.jsonl").write_bytes(treebytes)
(OUT/"Hepta_7ef_Tree_Verification.jsonl.gz").write_bytes(gzip.compress(treebytes,mtime=0))
(OUT/"EXACT_DELTA.json").write_text(json.dumps(delta,ensure_ascii=False,indent=2)+"\n")
counter=Counter(x["type"] for x in entries.values())
result={
 "schema":"hepta.main-7ef.reconstructed-inventory.v1",
 "base_commit":raw["base_commit"],"target_commit":raw["target_commit"],
 "root_tree":raw["target_root_tree"],
 "base_jsonl_bytes":len(base_bytes),"base_jsonl_sha256":hashlib.sha256(base_bytes).hexdigest(),
 "raw_increment_git":"ec6bd8d16d45f8951471c3a6697f04043222fe7e",
 "raw_increment_bytes":len(raw_bytes),"raw_increment_sha256":hashlib.sha256(raw_bytes).hexdigest(),
 "ancestor_tree_reads":len(responses),"entry_count":len(entries),
 "types":dict(counter),"tree_paths_including_root":len(trees),"unique_trees":len(set(trees.values())),
 "logical_blob_bytes":sum(x.get("size",0) for x in entries.values() if x["type"]=="blob"),
 "tree_hash_mismatches":len(bad),"all_path_delta":len(delta),"blob_path_delta":len(blob_delta),
 "added_blobs":sum(x["before"] is None for x in blob_delta),
 "modified_blobs":sum(x["before"] is not None and x["after"] is not None for x in blob_delta),
 "removed_blobs":sum(x["after"] is None for x in blob_delta),
 "new_or_modified_blob_bytes":sum(x["after"].get("size",0) for x in blob_delta if x["after"]),
 "inventory_jsonl_bytes":len(encoded),"inventory_jsonl_sha256":hashlib.sha256(encoded).hexdigest(),
 "tree_checks_jsonl_bytes":len(treebytes),"tree_checks_sha256":hashlib.sha256(treebytes).hexdigest(),
 "verifier_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 "qualification":"Complete frozen path/object identity reconstruction, not semantic proof of every source blob.",
 "science_runs":0,"ref_mutations":0
}
(OUT/"RESULT.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(result,ensure_ascii=False))
