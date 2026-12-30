import ast,hashlib,json,os,re,sys,zipfile
from pathlib import Path
p=json.load(sys.stdin)
config=p["selection"];O=Path(config["preparation_root"]);P=config["canonical_prefix"]
snapshot=Path(config["source_directory"]);assert not snapshot.exists()
def identity(data):
 return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
  git_blob_sha1=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest(),
  lines=len(data.splitlines()))
def read(path):
 path=Path(path);assert path.is_file() and not path.is_symlink(),str(path)
 assert path.stat().st_size<16*1024*1024,str(path)
 return path.read_bytes()
def write(path,data):
 path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data)
 assert path.read_bytes()==data
def json_bytes(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
builder=O/"BUILD_PUBLICATION_V1.py";write(builder,p["builder"].encode())
ast.parse(builder.read_text())
readme=O/"README_ZH.md";write(readme,p["readme"].encode())
selection_path=O/"PUBLICATION_SELECTION_V1.json";write(selection_path,json_bytes(config))
rows=[]
for item in config["entries"]:
 data=read(item["source_path"]);actual=identity(data)
 assert actual["bytes"]==item["bytes"] and actual["sha256"]==item["sha256"],item["source_path"]
 assert "lines" not in item or actual["lines"]==item["lines"],item["source_path"]
 rows.append(dict(item,**actual))
for item in config["additional_files"]:
 data=read(item["source_path"]);actual=identity(data)
 if "sha256" in item:assert actual["sha256"]==item["sha256"] and actual["bytes"]==item["bytes"]
 rows.append(dict(item,**actual))
for f,rel,category in [(builder,"publication_preparation/BUILD_PUBLICATION_V1.py","publication_preparation"),
 (selection_path,"publication_preparation/PUBLICATION_SELECTION_V1.json","publication_preparation"),
 (readme,"README_ZH.md","interpretation")]:
 rows.append(dict(source_path=str(f),relative_path=P+"/"+rel,category=category,**identity(read(f))))
by_dest={r["relative_path"]:r for r in rows};assert len(by_dest)==len(rows)
assert all(Path(r["relative_path"]).suffix in {".py",".md",".json",".jsonl",".patch",".log"} for r in rows)
assert all(r["relative_path"].startswith(P+"/") and ".." not in Path(r["relative_path"]).parts for r in rows)
for alias in config["aliases"]:
 data=read(alias["path"]);assert identity(data)["sha256"]==alias["sha256"] and len(data)==alias["bytes"]
 assert data==read(by_dest[alias["relative_path"]]["source_path"])
pubmap={}
for member in config["public_members"]:
 src=str(Path(config["public_root"])/member)
 matches=[r for r in rows if r["source_path"]==src];assert len(matches)==1
 pubmap[member]=dict(relative_path=matches[0]["relative_path"],bytes=matches[0]["bytes"],sha256=matches[0]["sha256"])
original=config["public_archive"];raw=read(original["path"])
assert identity(raw)["sha256"]==original["sha256"] and len(raw)==original["bytes"]
with zipfile.ZipFile(original["path"]) as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==config["expected_public_members"]
 assert set(z.namelist())==set(pubmap)
 for name,row in pubmap.items():assert z.read(name)==read(by_dest[row["relative_path"]]["source_path"]),name
assert len([r for r in rows if "/sources/science_repo/" in r["relative_path"]])==config["expected_scientific_sources"]
freeze=[r for r in rows if r["relative_path"]==P+"/sources/metadata/SOURCE_FREEZE.json"][0]
assert freeze["sha256"]==config["scientific_source_freeze_sha256"]
groups=[]
for category in config["category_order"]:
 current=None
 for row in [r for r in rows if r["category"]==category]:
  row["handwritten_lines"]=row.get("handwritten_lines_override", row["lines"] if (Path(row["relative_path"]).suffix in {".py",".md"} or row["category"]=="source_reviews") else 0)
  assert row["handwritten_lines"]<=500,row["relative_path"]
  if current is None or current["handwritten_lines"]+row["handwritten_lines"]>498:
   name="%02d_%s"%(len(groups)+1,category)
   current=dict(name=name,category=category,handwritten_lines=0,files=[],message="research: preserve global NDU training evidence "+category.replace("_"," ")+" "+str(len(groups)+1))
   groups.append(current)
  row["group"]=current["name"];row["publication_precondition"]="absent"
  row["original_path"]=row["source_path"]
  row["mechanical_copy_or_generated"]=row["handwritten_lines"]==0
  current["handwritten_lines"]+=row["handwritten_lines"];current["files"].append(row["relative_path"])
assert set(by_dest)=={f for g in groups for f in g["files"]}
snapshot.mkdir(mode=0o700)
for row in rows:
 data=read(row["source_path"]);assert identity(data)["sha256"]==row["sha256"]
 text=data.decode("utf-8")
 assert not re.search(r"""["\'](?:launch_nonce|lease_key|access_token|refresh_token|kernel_key|session_key|authorization_header|api_key|password)["\']\s*:""",text,re.I),"credential-like key in "+row["source_path"]
 write(snapshot/row["relative_path"],data)
for item in config["retained_generated"]:
 path=Path(item["path"]);assert path.is_file() and not path.is_symlink()
 before=path.stat();assert before.st_nlink==1 and before.st_size<=128*1024*1024
 size=0;digest=hashlib.sha256()
 with path.open("rb") as stream:
  for block in iter(lambda:stream.read(1024*1024),b""):
   size+=len(block);digest.update(block)
 actual=dict(bytes=size,sha256=digest.hexdigest())
 assert size==before.st_size and path.stat().st_mtime_ns==before.st_mtime_ns
 assert item["sha256"]==actual["sha256"] and item["bytes"]==actual["bytes"]
 item.update(publication_revalidated_as_opaque_bytes=True)
manifest_name=P+"/PUBLICATION_MANIFEST_V1.json"
manifest=dict(schema="hepta.publication-manifest.v1",stage=config["stage"],
 source_directory=str(snapshot),destination_directory="",canonical_prefix=P,
 file_count=len(rows),total_bytes=sum(r["bytes"] for r in rows),files=rows,groups=groups,
 manifest_self_group=groups[-1]["name"],expected_existing_git_blobs={},
 all_paths_are_new=True,all_original_failures_retained=True,scientific_passed=True,scientific_exit_code=0,
 scientific_reruns=0,public_archive=original,public_archive_member_map=pubmap,
 original_identity_aliases=config["aliases"],retained_generated_payloads=config["retained_generated"],
 private_payload_paths=[],private_data_policy="Only exact identities are published; all PT/checkpoints/media and original archives remain on ROG.",
 source_copy_policy="All95 original public ZIP members mapped exactly;33 scientific sources and52 packet members once. Repeated source/metadata aliases are explicit and byte checked.",
 handwritten_line_policy="All .py/.md and handwritten independent/root reviews counted including historical sources; generated JSON/logs and exact generated diffs count0. No archives added.",
 scientific_claim="One fixed four-arm training completed24 actual accepted updates. Original public audit208966/0 and later three-link supplement3593/0 retained. Both NDU arms slightly worse than matched mean; original speech degrades and all final speech models underperform silence/mean baselines. No new scientific run during publication.")
mdata=json_bytes(manifest);write(snapshot/manifest_name,mdata)
all_files={str(f.relative_to(snapshot)) for f in snapshot.rglob("*") if f.is_file()}
assert all_files==set(by_dest)|{manifest_name}
for row in rows:
 assert read(snapshot/row["relative_path"])==read(row["source_path"])
config_pub=dict(name=config["publication_name"],source_directory=str(snapshot),
 approved_base=config["approved_base"],manifest_name=manifest_name,
 manifest_sha256=identity(mdata)["sha256"],destination_directory="",file_count=len(rows)+1,
 allow_existing_directory=True,expected_existing_git_blobs={},
 groups=[dict(group=g["name"],message=g["message"]) for g in groups])
write(O/"PUBLISHER_CONFIG_V1.json",json_bytes(config_pub))
summary=[dict(group=g["name"],file_count=len(g["files"]),handwritten_lines=g["handwritten_lines"],message=g["message"]) for g in groups]
write(O/"GROUP_SUMMARY.json",json_bytes(summary))
receipt=dict(schema="hepta.global-ndu-training-publication-preparation.v1",all_exact=True,source_rows=len(rows),
 snapshot_file_count=len(all_files),total_source_bytes=sum(r["bytes"] for r in rows),
 manifest=dict(path=str(snapshot/manifest_name),**identity(mdata)),readme=dict(path=str(snapshot/P/"README_ZH.md"),**identity(read(readme))),
 groups=summary,public_archive_members=config["expected_public_members"],scientific_sources=config["expected_scientific_sources"],aliases_checked=len(config["aliases"]),
 scientific_reruns=0,private_tensor_deserializations=0,new_git_operations=0,
 inputs=dict(selection=identity(read(selection_path)),inventory=identity(read(config["source_inventory"]))),
 prior_initial54_scientific_failure_unchanged=True)
write(O/"PREPARE_RECEIPT_V1.json",json_bytes(receipt))
print(json.dumps(receipt,sort_keys=True))
