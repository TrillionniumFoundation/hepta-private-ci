import gzip,hashlib,json
from pathlib import Path
root=Path("/home/qian-qi/work/hepta-latest-cut-79313-ed6d")
metadata=json.loads((root/"INVENTORY_METADATA.json").read_text())
rows=[]
parts=[]
for index in range(metadata["part_count"]):
    path=root/"inventory_parts"/("part-%03d.json"%index)
    raw=path.read_bytes()
    parts.append({"path":str(path.relative_to(root)),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
    rows.extend(json.loads(raw))
assert len(rows)==46947
entries=[dict(zip(("path","mode","type","sha","size"),row)) for row in rows]
assert len({e["path"] for e in entries})==len(entries)
children={}
expected={"":metadata["summary"]["tree"]}
for e in entries:
    parent,_,name=e["path"].rpartition("/")
    children.setdefault(parent,[]).append((name,e))
    if e["type"]=="tree":
        expected[e["path"]]=e["sha"]
checked=[]
for path,sha in sorted(expected.items()):
    records=children.get(path,[])
    ordered=sorted(records,key=lambda pair:pair[0].encode()+(b"/" if pair[1]["type"]=="tree" else b""))
    raw=b"".join((e["mode"].lstrip("0")+" "+name).encode()+b"\0"+bytes.fromhex(e["sha"]) for name,e in ordered)
    actual=hashlib.sha1(b"tree "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    assert actual==sha, (path,actual,sha)
    checked.append({"path":path,"sha":sha,"entries":len(records)})
assert len(checked)==6522
metadata["entries"]=entries
metadata["independent_tree_reconstruction"]={"all_match":True,"trees_including_root":len(checked),"algorithm":"Reassemble Git tree bytes from every direct child (Git name ordering/mode/OID), then standard SHA1 identity verification; no blob contents fetched by inventory."}
raw=(json.dumps(metadata,ensure_ascii=False,separators=(",",":"))+"\n").encode()
output=root/"HEPTA_REPOSITORY_INVENTORY_79313c58.json"
with output.open("xb") as stream:stream.write(raw)
packed=gzip.compress(raw,mtime=0)
with (root/(output.name+".gz")).open("xb") as stream:stream.write(packed)
summary={"ref":metadata["summary"]["ref"],"root_tree":metadata["summary"]["tree"],"summary":metadata["summary"],"reassembled_git_trees":len(checked),"all_git_tree_ids_match":True,"inventory":{"path":str(output),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},"gzip":{"path":str(root/(output.name+".gz")),"bytes":len(packed),"sha256":hashlib.sha256(packed).hexdigest()},"parts":parts,"meaning":"Complete path/blob identity inventory, not a line-by-line semantic audit or qualification of all listed code."}
(root/"INVENTORY_RECEIPT.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary),flush=True)
