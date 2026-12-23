import ast,difflib,hashlib,json,os,pathlib,stat,sys,time
ROOT=pathlib.Path("/home/qian-qi/.cache/ndu-omni-maps-diagnostics-source-282018167c22-v1")
PARENT=pathlib.Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-jieba-source-v1/stage_v1/source")
def need(ok,k):
 if not ok:raise ValueError(k)
def identity(p):
 st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"ordinary_single_link:"+str(p))
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(p,v):
 b=(json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return identity(p)
def ast_methods(raw):
 tree=ast.parse(raw)
 cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="LoadedClosure")
 return tree,{n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
paths={"candidate_loaded_closure":ROOT/"candidate_v1/loaded_closure.py",
 "parent_loaded_closure":ROOT/"parent_v1/loaded_closure.py",
 "official_wheels":PARENT/"official_wheels.py","torch_overlay":PARENT/"torch_overlay.py",
 "check_maps":ROOT/"qualification/check_maps.py"}
before={k:identity(p) for k,p in paths.items()}
need(identity(PARENT/"SOURCE_FREEZE.json")=={"bytes":6070,"sha256":"1d0c94685c615b73d8249aa1661eb0638bfd99e303f0b09d18d21e293bce4097"},"parent_freeze_pin")
parent_freeze=json.loads((PARENT/"SOURCE_FREEZE.json").read_text())
parent_before={name:identity(PARENT/name) for name in parent_freeze["sources"]}
need(parent_before==parent_freeze["sources"] and len(parent_before)==21,"all_21_parent_source_bytes")
need(before["parent_loaded_closure"]=={"bytes":34026,"sha256":"e5f0c5148b0881b2ba65e219fab3953de625e68b53962cb8c9d7d98cab4ef24d"},"parent_pin")
need(identity(PARENT/"loaded_closure.py")==before["parent_loaded_closure"],"saved_parent_equals_frozen_source")
need(before["official_wheels"]=={"bytes":25405,"sha256":"f4e72b4460c80ae61cca33f2db4492ffe52ee6149dad981aee6ef6fb499ed66b"},"official_parent_pin")
need(before["torch_overlay"]=={"bytes":9468,"sha256":"de35313ebb911d415120fa5faa9af138b7e4a18e7c0c7c1a8a12a2a4a06bb67c"},"overlay_parent_pin")
old=paths["parent_loaded_closure"].read_text();new=paths["candidate_loaded_closure"].read_text()
oldtree,oldmethods=ast_methods(old);newtree,newmethods=ast_methods(new)
modified={"__init__","diagnostics","observe"}
added={"_snapshot_maps","_record_maps_rejection","_observe_maps"}
need(set(newmethods)-set(oldmethods)==added and set(oldmethods)<=set(newmethods),"method_scope")
unchanged=sorted(set(oldmethods)-modified)
for name in unchanged:need(ast.dump(oldmethods[name])==ast.dump(newmethods[name]),"unchanged_method:"+name)
oldtop=[n for n in oldtree.body if not isinstance(n,ast.ClassDef)]
newtop=[n for n in newtree.body if not isinstance(n,ast.ClassDef)]
need([ast.dump(n) for n in oldtop]==[ast.dump(n) for n in newtop],"all_nonclass_nodes_unchanged")
for path in paths.values():ast.parse(path.read_bytes(),filename=str(path))
checker=ast.parse(paths["check_maps"].read_bytes())
constants={n.targets[0].id:ast.literal_eval(n.value) for n in checker.body
 if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
 and n.targets[0].id in ("PLAN","IDS","METHODS")}
need(len(constants["IDS"])==16 and constants["PLAN"]["checks"]==64 and
 constants["PLAN"]["accept"]==3 and constants["PLAN"]["reject"]==13,"declared_plan_only")
patch="".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
 fromfile="a/loaded_closure.py",tofile="b/loaded_closure.py"))
with (ROOT/"review/REVISION_01.patch").open("x") as f:f.write(patch);f.flush();os.fsync(f.fileno())
runtime_parent=json.loads((ROOT/"review/PARENT_QUALIFICATION_BINDINGS.json").read_text())
runtime=runtime_parent["runtime"]
need(list(sys.version_info[:3])==runtime["version"],"metadata_python_version")
for path,pin in runtime["files"].items():need(identity(pathlib.Path(path))==pin,"existing_runtime_identity:"+path)
sources={k:{"path":str(paths[k]),**row} for k,row in before.items()}
bindings={"schema":"hepta.omni.maps-diagnostic-bindings.v1","parent_publication":"5c878bb206630f6e823552dce36a9b33e91d619f",
 "parent_freeze":{"path":str(PARENT/"SOURCE_FREEZE.json"),**identity(PARENT/"SOURCE_FREEZE.json")},
 "sources":sources,"runtime":runtime,"plan":constants["PLAN"],
 "locations":{"cache":str(ROOT/"qualification_cache_v1"),"output":str(ROOT/"qualification_run_v1")},
 "resource":{"internal_seconds":100,"h_seconds":120,"memory_bytes":536870912,"cpu_percent":100,"output_bytes":16777216}}
need(not (ROOT/"qualification_cache_v1").exists() and not (ROOT/"qualification_run_v1").exists(),"qualification_not_started")
binding_pin=save(ROOT/"SOURCE_BINDINGS.json",bindings)
request={"host":"rog","executable":runtime["executable"],
 "args":["-I","-S","-B","-X","pycache_prefix="+bindings["locations"]["cache"],
 str(paths["check_maps"]),str(ROOT/"SOURCE_BINDINGS.json"),binding_pin["sha256"],bindings["locations"]["output"]],
 "cwd":str(ROOT),"timeout_seconds":120,"memory_max_bytes":536870912,"cpu_quota_percent":100,"nice":10,
 "idempotency_key":"ndu-omni-maps-diagnostic-qualification-282018167c22-v1"}
save(ROOT/"QUALIFICATION_REQUEST.template.json",{"dispatch_authorized":False,"requires_root_publication_and_review":True,"request":request})
after={k:identity(p) for k,p in paths.items()};need(before==after,"static_source_unchanged")
need(parent_before=={name:identity(PARENT/name) for name in parent_before},"all_parent_source_bytes_unchanged")
report={"schema":"hepta.omni.maps-diagnostic-static-review.v1","passed":True,"before":before,"after":after,
 "ast_parsed_files":len(paths),"unchanged_original_methods":unchanged,"changed_original_methods":sorted(modified),
 "new_methods":sorted(added),"global_nodes_unchanged":True,"plan":constants["PLAN"],
 "qualification_executed":False,"candidate_imports":0,"provider_actions":0,
 "runtime_files_byte_checked":len(runtime["files"]),"parent_source_bytes_checked":21,
 "patch_lines":len(patch.splitlines()),"added_lines":sum(l.startswith("+") and not l.startswith("+++") for l in patch.splitlines()),
 "removed_lines":sum(l.startswith("-") and not l.startswith("---") for l in patch.splitlines())}
save(ROOT/"review/STATIC_RESULT.json",report)
files={}
for name in ("parent_v1/loaded_closure.py","candidate_v1/loaded_closure.py","qualification/check_maps.py",
 "PROTOCOL_ZH.md","review/SELF_REVIEW_ZH.md","review/PARENT_QUALIFICATION_BINDINGS.json",
 "review/BUILD_STATIC_REVIEW.py","review/STATIC_REQUEST.private.json","SOURCE_BINDINGS.json",
 "QUALIFICATION_REQUEST.template.json","review/REVISION_01.patch","review/STATIC_RESULT.json"):
 p=ROOT/name
 files[name]={**identity(p),"lines":len(p.read_text().splitlines())}
manifest={"schema":"hepta.omni.maps-diagnostic-source-manifest.v1","files":files,"source_only":True,
 "qualification_executed":False,"production_source_changes":1,"parent_production_sources":21}
save(ROOT/"SOURCE_MANIFEST.json",manifest)
print(json.dumps({"passed":True,"root":str(ROOT),"candidate":before["candidate_loaded_closure"],
 "checker":before["check_maps"],"bindings":binding_pin,"manifest":identity(ROOT/"SOURCE_MANIFEST.json"),
 "ast_files":len(paths),"runtime_files":len(runtime["files"]),"added_lines":report["added_lines"],
 "removed_lines":report["removed_lines"],"qualification_executed":False},separators=(",",":")),flush=True)
