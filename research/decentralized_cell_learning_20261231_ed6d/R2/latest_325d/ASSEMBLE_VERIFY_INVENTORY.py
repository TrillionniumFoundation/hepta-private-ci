import collections,datetime,gzip,hashlib,json,pathlib
R=pathlib.Path(__file__).resolve().parent
P=json.loads((R/"INCREMENTAL_TREE_PAYLOAD.json").read_text())
oldraw=pathlib.Path(P["source_inventory_gzip"]).read_bytes()
assert hashlib.sha256(oldraw).hexdigest()==P["source_inventory_gzip_sha256"]
old=json.loads(gzip.decompress(oldraw)); om={e["path"]:e for e in old["entries"]}; out={}
def add(e):
 p=e["path"]
 assert p not in out,("duplicate",p)
 out[p]={k:e[k] for k in ("path","mode","type","sha","size") if k in e}
for q in P["new_trees"]:
 assert q["data"]["truncated"] is False
 for x in q["data"]["tree"]:
  e=dict(x);e["path"]=(q["prefix"]+"/" if q["prefix"] else "")+x["path"];add(e)
for reuse in P["reused_subtrees"]:
 src=reuse.get("source_path",reuse["path"])
 assert om[src]["type"]=="tree" and om[src]["sha"]==reuse["sha"]==out[reuse["path"]]["sha"]
 for x in old["entries"]:
  if x["path"].startswith(src+"/"):
   e=dict(x);e["path"]=reuse["path"]+x["path"][len(src):];add(e)
es=sorted(out.values(),key=lambda x:x["path"])
types=dict(collections.Counter(e["type"] for e in es));bb=sum(e.get("size",0) for e in es if e["type"]=="blob")
ex=P["expected_summary"]
assert len(es)==ex["entries"] and types==ex["types"] and bb==ex["blob_bytes"]
kids=collections.defaultdict(list)
for e in es:
 parent,_,name=e["path"].rpartition("/")
 if parent:assert out[parent]["type"]=="tree",e["path"]
 kids[parent].append((name,e))
te={"":P["commit"]["tree"]["sha"]};te.update({e["path"]:e["sha"] for e in es if e["type"]=="tree"});proof=[]
for p,expected in sorted(te.items()):
 row=sorted(kids[p],key=lambda x:x[0].encode()+ (b"/" if x[1]["type"]=="tree" else b""))
 b=b"".join((("40000" if e["mode"]=="040000" else e["mode"])+" "+name).encode()+b"\0"+bytes.fromhex(e["sha"]) for name,e in row)
 actual=hashlib.sha1(b"tree "+str(len(b)).encode()+b"\0"+b).hexdigest()
 assert actual==expected,(p,expected,actual)
 proof.append({"path":p,"expected_sha1":expected,"actual_sha1":actual,"direct_entries":len(row),"raw_tree_bytes":len(b)})
delta=[]
for p in sorted(set(om)|set(out)):
 a=om.get(p);b=out.get(p)
 if (a and a["type"]!="blob") or (b and b["type"]!="blob"):continue
 if a and b and a["sha"]==b["sha"] and a["mode"]==b["mode"]:continue
 delta.append({"path":p,"status":"added" if a is None else "removed" if b is None else "modified","before_sha":a["sha"] if a else None,"sha":b["sha"] if b else None,"size":b.get("size") if b else None,"mode":b["mode"] if b else a["mode"]})
summary=dict(ex);summary.update(all_git_tree_objects_recomputed=True,tree_objects_including_root=len(proof),changed_blobs=len(delta),delta_status_counts=dict(collections.Counter(e["status"] for e in delta)))
inv={"schema":"hepta.repository-incremental-complete-inventory.v1","repository":"TrillionniumFoundation/hepta-private-ci","commit":P["commit"],"summary":summary,"new_tree_queries":[{"path":q["prefix"],"sha":q["data"]["sha"],"recursive":q["recursive"],"truncated":False,"entries":len(q["data"]["tree"]),"url":q["data"]["url"]} for q in P["new_trees"]],"reused_subtrees":P["reused_subtrees"],"source_inventory":{"ref":old["summary"]["ref"],"tree":old["summary"]["tree"],"json_gzip_sha256":P["source_inventory_gzip_sha256"]},"entries":es}
def write(name,x):
 raw=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode();(R/name).write_bytes(raw);return raw
write("HEPTA_REPOSITORY_INVENTORY_325d0835.json",inv)
write("BLOB_DELTA.json",delta)
write("TREE_OBJECT_VERIFICATION.json",{"schema":"hepta.inventory-tree-object-proof.v1","ref":P["commit"]["sha"],"root":P["commit"]["tree"]["sha"],"all_matches":True,"count":len(proof),"trees":proof})
for name in ("HEPTA_REPOSITORY_INVENTORY_325d0835.json","TREE_OBJECT_VERIFICATION.json","INCREMENTAL_TREE_PAYLOAD.json"):
 (R/(name+".gz")).write_bytes(gzip.compress((R/name).read_bytes(),compresslevel=9,mtime=0))
files=[]
for f in sorted(R.iterdir()):
 if f.is_file() and f.name!="INVENTORY_RECEIPT.json":
  b=f.read_bytes();files.append({"path":f.name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()})
receipt={"schema":"hepta.inventory-receipt.v1","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"ref":P["commit"]["sha"],"tree":P["commit"]["tree"]["sha"],"summary":summary,"source_inventory":{"path":P["source_inventory_gzip"],"sha256":hashlib.sha256(oldraw).hexdigest()},"all_new_queries_truncated_false":True,"all_tree_objects_recomputed":True,"old_inventory_changed":False,"semantic_all_line_audit":False,"files":files}
write("INVENTORY_RECEIPT.json",receipt)
print(json.dumps({"root":str(R),"summary":summary,"receipt_sha256":hashlib.sha256((R/"INVENTORY_RECEIPT.json").read_bytes()).hexdigest(),"files":files}))
