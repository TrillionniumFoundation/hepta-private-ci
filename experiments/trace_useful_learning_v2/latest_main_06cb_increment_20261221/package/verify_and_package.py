import json,sys,pathlib,hashlib,difflib,tarfile
p=json.load(sys.stdin)
out=pathlib.Path("/private/tmp/hepta-repo-main-refresh-d01ae8c518bc-v1")
def digest(b):return hashlib.sha256(b).hexdigest()
def put(path,b):
 f=out/path;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open("xb") as h:h.write(b)
def putj(path,v):put(path,(json.dumps(v,ensure_ascii=False,indent=2)+"\n").encode())
m=p["metadata"]
def mapping(tree):
 if tree.get("truncated"):raise RuntimeError("truncated tree")
 return {e["path"]:{k:e[k] for k in ("path","mode","type","sha")} for e in tree["tree"]}
b=mapping(m["root_base"]);a=mapping(m["root_06cb"])
delta=[k for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)]
if len(a)!=56 or len(b)!=56 or delta!=["research","tools"]:raise RuntimeError("unexpected root delta")
if a["codex-rs"]["sha"]!="72e4b67887554cc41f7750496b1edd9687cde22c":raise RuntimeError("codex changed")
closing={}
for request,result in zip(m["closing_refs"]["requests"],m["closing_refs"]["results"]):
 if result["status"]!="fulfilled" or result["value"].get("isError"):raise RuntimeError("ref read failed")
 value=json.loads(result["value"]["structuredContent"]["content"]);closing[request["name"]]=value["object"]["sha"]
expected={"hepta_main":"06cb7eee504efe93169ab68fc1e5e504a3ab2c67","chain_main":"59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88","chain_research":"7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f"}
if closing!=expected:raise RuntimeError("closing pin mismatch")
cmp=m["compare_base_to_7421"]["value"]["structuredContent"];cmp2=m["compare_7421_to_06cb"]["value"]["structuredContent"]
if (cmp["ahead_by"],cmp["behind_by"],cmp2["ahead_by"],cmp2["behind_by"])!=(137,0,1,0):raise RuntimeError("compare mismatch")
commit=json.loads(m["closing_commit"]["value"]["structuredContent"]["content"])
if [q["sha"] for q in commit["parents"]]!=["742126b00649e92b631fc098c0577c237d334f9e"]:raise RuntimeError("not direct successor")
new=sum(x["before"] is None and x["after"] is not None for x in p["researchDelta"])
modified=sum(x["before"] is not None and x["after"] is not None for x in p["researchDelta"])
if (new,modified)!=(36,4):raise RuntimeError("research scope")
leaf=[{"directory":x["path"],**y} for x in p["hcsnDelta"] for y in x["changes"]]
if len(leaf)!=14 or sum(x["before"] is None for x in leaf)!=7 or any(x["after"]["type"]!="blob" for x in leaf):raise RuntimeError("hcsn leaf delta")
pins=[]
for s in p["sources"]:
 data=s["content"].encode();git=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
 if git!=s["blob"]:raise RuntimeError("blob mismatch "+s["path"])
 rel="snapshots/"+s["group"]+"/"+s["path"];put(rel,data)
 pins.append({k:v for k,v in s.items() if k!="content"}|{"bytes":len(data),"sha256":digest(data),"snapshot":rel})
putj("SOURCE_MANIFEST.json",{"sources":pins})
for key,value in m.items():putj("metadata/"+key+".json",value)
putj("ROOT_ASSESSMENT.json",p["rootassessment"])
putj("RESEARCH_DIRECTORY_DELTA.json",p["researchDelta"])
putj("HCSN_COMPLETE_LEAF_DELTA.json",p["hcsnDelta"])
by={(s["group"],s["path"]):s for s in p["sources"]}
diff=[]
for group,path in sorted(by):
 if group!="after":continue
 before=by[("before",path)]["content"];after=by[(group,path)]["content"]
 diff.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="d636/"+path,tofile="7421-and-06cb/"+path))
put("HCSN_SOURCE_DIFF.patch","".join(diff).encode())
put("REPO_MAIN_REFRESH_20261221_ZH.md",p["report"].encode())
putj("BYTE_CHECK_RESULT.json",{"scope":"read-only source/metadata identity; no scientific, Rust or functional execution",
 "closing_refs":closing,"root_entries":56,"changed_root_entries":delta,"unchanged_codex_sha":a["codex-rs"]["sha"],
 "ahead_commits_from_d636":138,"compare_initial_files_capped_at":len(cmp["files"]),
 "research_7421_new_dirs":new,"research_7421_changed_dirs":modified,"closing_single_commit_files":len(cmp2["files"]),
 "hcsn_complete_leaf_changes":len(leaf),"retrieved_sources_verified_by_git_blob":len(pins),
 "new_tests_executed":0,"new_science_executed":0,"source_or_refs_modified":False})
manifest=[]
for f in sorted(out.rglob("*")):
 if f.is_file():
  raw=f.read_bytes();manifest.append({"path":str(f.relative_to(out)),"bytes":len(raw),"sha256":digest(raw)})
putj("MANIFEST.json",{"schema":"hepta.repo-main-refresh.manifest.v1","files":manifest,"excludes":["MANIFEST.json","external tar and receipt"]})
archive=out.parent/(out.name+".tar.gz")
with tarfile.open(archive,"x:gz") as tar:tar.add(out,arcname=out.name)
with tarfile.open(archive,"r:gz") as tar:
 for item in manifest:
  raw=tar.extractfile(out.name+"/"+item["path"]).read()
  if len(raw)!=item["bytes"] or digest(raw)!=item["sha256"]:raise RuntimeError("tar identity")
 count=sum(item.isfile() for item in tar.getmembers())
 if count!=len(manifest)+1:raise RuntimeError("tar count")
raw=archive.read_bytes();report=(out/"REPO_MAIN_REFRESH_20261221_ZH.md").read_bytes()
receipt={"directory":str(out),"archive":str(archive),"archive_bytes":len(raw),"archive_sha256":digest(raw),
 "regular_files":count,"report_bytes":len(report),"report_sha256":digest(report),
 "manifest_sha256":digest((out/"MANIFEST.json").read_bytes()),"end_observation_pin":closing["hepta_main"]}
receiptpath=out.parent/(out.name+"-receipt.json")
with receiptpath.open("x") as f:json.dump(receipt,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps(receipt,ensure_ascii=False))
