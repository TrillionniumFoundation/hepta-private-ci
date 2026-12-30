import ast,hashlib,json,os,pathlib,sys
p=json.load(sys.stdin);root=pathlib.Path(p["root"]);base=root.parent
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def exact(path,pin=None):
 path=pathlib.Path(path)
 assert path.is_file() and not path.is_symlink(),str(path)
 before=path.stat();raw=path.read_bytes();after=path.stat()
 assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 assert pin is None or ident(raw)==pin,str(path)
 return raw
def write(name,value):
 raw=(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()
 with (root/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 assert exact(root/name)==raw
 return ident(raw)
deps={};sources={};origins={};dependency_pins=[]
for relative,freeze_name,location_name,expected in p["dependencies"]:
 directory=base/relative
 raw=exact(directory/freeze_name,expected);obj=json.loads(raw)
 locraw=exact(directory/location_name);loc=json.loads(locraw)
 dependency_pins.append(dict(directory=relative,freeze=dict(file=freeze_name,**ident(raw)),
   locations=dict(file=location_name,**ident(locraw))))
 bypath={r["relative_path"]:r for r in loc["files"]}
 declared=obj["files"]+obj.get("inherited",[])
 assert len(bypath)==len(loc["files"])==len(declared)
 for row in declared:
  rel=row["relative_path"];pin={k:row[k] for k in ("bytes","sha256")}
  location=bypath[rel];assert {k:location[k] for k in pin}==pin
  content=exact(location["source_path"],pin)
  if rel in deps:assert deps[rel]==pin,(rel,"dependency conflict")
  else:deps[rel]=pin;sources[rel]=location["source_path"];origins[rel]=relative
  if rel.endswith(".py"):ast.parse(content,filename=rel)
assert len(deps)==74
newrows=[];group_lines={}
for name,text in p["own_files"].items():
 path=root/name;raw=exact(path);assert raw==text.encode(),name
 rel=p["namespace"]+"/"+name
 assert rel not in deps
 if name.endswith(".py"):
  tree=ast.parse(raw,filename=name)
  assert not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree))
 group=p["groups"][name]
 group_lines[group]=group_lines.get(group,0)+(len(raw.splitlines()) if name.endswith(".py") else 0)
 deps[rel]=ident(raw);sources[rel]=str(path);origins[rel]="new_qualification"
 newrows.append(dict(local_name=name,relative_path=rel,group=group,lines=len(raw.splitlines()),**ident(raw)))
assert all(n<500 for g,n in group_lines.items()),group_lines
assert len(newrows)==20 and len(deps)==94
rows=[]
for rel,pin in sorted(deps.items()):
 new=next((r for r in newrows if r["relative_path"]==rel),None)
 rows.append(dict(relative_path=rel,**pin,provenance=origins[rel],
   group=new["group"] if new else "inherited_exact",new_logical_lines=new["lines"] if new and rel.endswith(".py") else 0))
history=[]
for path in sorted((root/"source_history").rglob("*")):
 if path.is_file():history.append(dict(relative_path=str(path.relative_to(root)),**ident(exact(path))))
history_pin=write("QUALIFICATION_SOURCE_HISTORY_V1.json",dict(schema="hepta.conditional-selector-pre-review-history.v1",
 source_only=True,scientific_runs=0,files=history,
 corrections=["actual owner snapshots read replaces nonexistent load_current helper",
  "actual native receipt returncode and unique invocation identity",
  "preserve primary exceptions and model/RNG/flag state",
  "include recovery groups and raw validation pins in post-seal oracle",
  "explicit synthetic empty-cell branch is not real-data support evidence"]))
freeze=dict(schema="hepta.conditional-selector-qualification-source.v1",status="SOURCE_ONLY",
 files=rows,dependencies=dependency_pins,core_generation=p["core_generation"],
 new_groups=[dict(name=g,new_python_lines=n,file_count=sum(r["group"]==g for r in newrows)) for g,n in group_lines.items()],
 maximum_native_attempts=11,maximum_neural_root_entries=162,decimal_roots_full_support=1992,
 actual_inputs_status="PENDING_ACTUAL_DATA_AND_ROOT_RUN_REVIEW",scientific_runs=0,
 core_source_modified_by_qualification=False,source_history=history_pin)
fp=write("SOURCE_FREEZE_V1.json",freeze)
lp=write("SOURCE_LOCATIONS_V1.json",dict(schema="hepta.conditional-selector-qualification-locations.v1",
 files=[dict(row,source_path=sources[row["relative_path"]]) for row in rows]))
candidate=dict(schema="hepta.conditional-selector-qualification-candidate.v1",status="SOURCE_ONLY",
 source_freeze=fp,source_locations=lp,source_history=history_pin,files=len(rows),new_files=newrows,
 inherited_files=74,new_python_files=sum(r["local_name"].endswith(".py") for r in newrows),
 groups=freeze["new_groups"],entry=p["namespace"]+"/qualify_selector.py",
 fixed_requests=["davis:train:bear:w0000","davis:validation:blackswan:w0000","davis:test:bmx-trees:w0000","davis:test:scooter-black:w0000"],
 protocol=p["namespace"]+"/PRE_RUN_PROTOCOL_V1_ZH.md",
 limits=dict(native_attempts=11,neural_root_entries=162,owner_per_path=32,
  cpu_affinity_count=1,per_process_AS_bytes=16*1024**3,aggregate_cgroup_bytes=2*1024**3,whole_scientific_seconds=600),
 pure_rejections=37,owner_rejections=20,repeat_paid_plan_each_supported_case=True,charged_native_failure=1,
 recovery=dict(capture="bear",exit_code=77,committed_slot=1,local_slot=0,remaining_actual_slots=7,fresh_raw_calls=0,fresh_native_calls=0),
 reference=dict(precision=100,bisection_iterations=280,residual="1e-70",comparison_slack="1e-60",
   roots_per_supported_ndu_including_recovery=312,roots_per_scored_path=18,maximum_total=1992),
 scope="only ten front-loaded canonical executable plans under the declared empirical paired terminal law",
 actual_data_or_bank_identity=None,run_permission=False,model_calls=0,native_calls=0,
 candidate_imports=0,numerical_reference_calls=0,training_updates=0,
 negative_economic_results_must_be_preserved=True,
 no_natural_conditional_calibration_or_statistical_global_optimality_claim=True)
cp=write("QUALIFICATION_CANDIDATE_V1.json",candidate)
receipt=write("SOURCE_PREPARATION_RECEIPT_V1.json",dict(schema="hepta.conditional-selector-source-preparation.v1",
 all_exact=True,all_ast_parsed=True,candidate_imports=0,model_calls=0,native_calls=0,numerical_calls=0,
 dependencies=dependency_pins,source_freeze=fp,source_locations=lp,candidate=cp,
 own_files=newrows,history_files=len(history),all_new_python_groups_below_500=all(n<500 for n in group_lines.values())))
print(json.dumps(dict(source_only=True,source_freeze=fp,locations=lp,candidate=cp,receipt=receipt,
 source_count=len(rows),new_files=len(newrows),groups=freeze["new_groups"])))
