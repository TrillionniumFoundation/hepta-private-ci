"""Freeze one new bounded BVLS experiment; no scientific imports or task rows."""
import ast, base64, hashlib, json, os, pathlib, sys, time
ROOT=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-bvls-bounded-static-20261225-v1")
PREP=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-bvls-bounded-preparation-20261225-v1")
OUTPUT=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-bvls-bounded-run-20261225-v1")
TRANSPORT=pathlib.Path("/home/qian-qi/bvlsfcf225v1")
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(p,cap=16777216):
    f=pathlib.Path(p["path"])
    require(f.is_file() and not f.is_symlink() and f.stat().st_size<=cap,"ordinary bounded original")
    raw=f.read_bytes()
    require(len(raw)==p["bytes"] and hashlib.sha256(raw).hexdigest()==p["sha256"],"original identity")
    return raw
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(path,data): return write(path,(json.dumps(data,sort_keys=True,indent=2)+"\n").encode())
payload=json.load(sys.stdin)
base_pin=payload["base_execution_inputs"]; base=json.loads(read(base_pin))
old_manifest=json.loads(read(base["source_manifest"]))
require(len(old_manifest["files"])==88,"original 88 source members")
for p in (ROOT,PREP,OUTPUT,TRANSPORT): require(not p.exists() and not p.is_symlink(),"fresh destination")
overlays={r["path"]:r for r in payload["overlays"]}
require(set(overlays)=={"source/bounded_bvls_entry.py","source/bounded_bvls_gate.py","source/feature_native.py","source/native_science_child.py"},"exact four reviewed overlays")
ready={}
for r in old_manifest["files"]:
    rel=pathlib.PurePosixPath(r["path"])
    require(not rel.is_absolute() and ".." not in rel.parts,"contained member")
    ready[r["path"]]=read({**r,"path":str(pathlib.Path(base["source_root"])/rel)})
for name,r in overlays.items():
    raw=base64.b64decode(r["content_base64"],validate=True)
    require(len(raw)==r["bytes"] and hashlib.sha256(raw).hexdigest()==r["sha256"],"exact overlay")
    ast.parse(raw,filename=name); ready[name]=raw
require(len(ready)==90,"original members plus two")
shared=json.loads(read(payload["original_shared_inputs"]))
require(payload["original_shared_inputs"]["path"]==str(pathlib.Path(base["output_directory"])/"SHARED_INPUTS.json"),"original shared inputs")
schedule=shared["schedules"]["20261223101"]; read(schedule)
for name,raw in ready.items():
    if name.endswith(".py"): ast.parse(raw,filename=name)
ROOT.mkdir(mode=0o700); PREP.mkdir(mode=0o700); actual=[]
for name,raw in sorted(ready.items()):
    r=write(ROOT/name,raw); actual.append({"path":name,"bytes":r["bytes"],"sha256":r["sha256"]})
manifest=put(ROOT/"SOURCE_MANIFEST.json",{
"schema":"hepta.learn.har.a4-sources.v2","scientific_protocol_sha256":base["protocol_sha256"],"files":actual,
"base_source_manifest":base["source_manifest"],"state":"STATIC_NEW_BOUNDED_BVLS_INTEGRATION_NOT_EXECUTED",
"changed_original_members":["source/feature_native.py","source/native_science_child.py"],
"added_members":["source/bounded_bvls_entry.py","source/bounded_bvls_gate.py"],"source_member_count":90,"old_formal_study_resume":False})
fields=("a2_binary","a2_capacity_admission","a2_parent_qualification","a2_qualification","a2_source_manifest","baseline_dependencies","curator_result","encoding_files","libraries","python","runtime_owner_contract")
config={key:base[key] for key in fields}; now=time.time_ns()//1000000
config.update({"schema":"hepta.learn.bvls-integration-inputs.v1","scope":payload["scope"],"protocol_sha256":base["protocol_sha256"],
"base_execution_inputs":base_pin,"original_shared_inputs":payload["original_shared_inputs"],"frozen_schedule":schedule,
"source_manifest":manifest,"source_root":str(ROOT),"study_id":"fcf2-bvls-bounded-20261225-v1",
"logical_cell_id":base["logical_cell_id"],"output_directory":str(OUTPUT),"transport_root":str(TRANSPORT),
"owner_valid_from_ms":now-60000,"owner_expires_ms":now+24*3600*1000})
cp=put(PREP/"EXECUTION_INPUTS.json",config)
gp=put(PREP/"ROOT_GO.json",{"schema":"hepta.learn.bvls-integration-go.v1","status":"GO","stage":"bounded_bvls_one_generation",
"execution_inputs_sha256":cp["sha256"],"source_manifest_sha256":manifest["sha256"],"scope":payload["scope"],
"authorization":"user requested continued proofs, bounded experiments and implementation","old_study_resume":False,"automatic_retries":0})
put(PREP/"ROOT_STAGING_INPUT.json",payload)
out={"schema":"hepta.root.bvls-staging.v1","status":"FROZEN_NOT_EXECUTED","inputs":cp,"go":gp,"manifest":manifest,
"source_root":str(ROOT),"output":str(OUTPUT),"transport":str(TRANSPORT),"source_member_count":len(actual),
"task_data_rows_read":0,"Reader_calls":0,"native_calls":0,"solver_calls":0}
result=put(PREP/"STAGING_RESULT.json",out)
print(json.dumps({"result":result,**out},sort_keys=True))

