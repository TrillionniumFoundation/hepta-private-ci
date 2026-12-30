import ast,difflib,hashlib,json,os,sys
from pathlib import Path
p=json.load(sys.stdin);root=Path(p["root"]);os.umask(0o077)
def ident(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def write(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise ValueError("write readback mismatch")
 return ident(raw)
before={};old={}
for row in p["parents"]:
 path=Path(row["path"]);raw=path.read_bytes()
 if ident(raw)!={k:row[k] for k in ("bytes","sha256")}:raise ValueError("parent source identity")
 before[str(path)]=ident(raw);old[row["relative_path"]]=raw
for name,text in p["files"].items():
 if name.endswith(".py"):ast.parse(text,filename=name)
 if name.endswith(".json"):json.loads(text)
if len(p["files"])!=8 or len(old)!=8:raise ValueError("eight active and eight parent transport files")
if p["files"]["baseline_setup_supervisor_v1.py"].encode()!=old["baseline_setup_supervisor_v1.py"]:raise ValueError("original600 supervisor must be unchanged")
root.mkdir(mode=0o700)
rows=[];diffs=[]
for name,text in sorted(p["files"].items()):
 raw=text.encode();pin=write(root/name,raw);rows.append(dict(relative_path=name,**pin))
 parent_name="RUN_SELECTOR.py" if name=="RUN_COPY.py" else name
 diffs.extend(difflib.unified_diff(old[parent_name].decode().splitlines(True),text.splitlines(True),fromfile="selector_transport_v1/"+parent_name,tofile="copy15_transport_v1/"+name))
for name,raw in sorted(old.items()):write(root/"source_history/selector_transport_v1"/name,raw)
patch=write(root/"TRANSPORT_DERIVATION_V1.patch","".join(diffs).encode())
mapping={"schema":"hepta.copy-catalog-transport-parent-map.v1","parent_files":p["parents"],"original_parent_files_unchanged":True,"unchanged_supervisor_sha256":"8ab67a16fe91aa72a7daf8d3fb18d79d593b729424dd67961f3f016d89e43bde","changes":["133-source Copy15 full entry and original35 inputs/ACTUAL_INPUTS unchanged","copy-specific bounded public path rules; all unknowns private","actual cpu.max equality required in addition to memory/PID/AS/affinity","current ROOT execution authority separate from old selector input flag","supervisor code0 and passed both required; original source/thresholds unchanged"]}
parent_pin=write(root/"PARENT_SOURCE_IDENTITIES_V1.json",(json.dumps(mapping,sort_keys=True,indent=2)+"\n").encode())
freeze={"schema":"hepta.copy-catalog-transport-source-freeze.v1","files":rows,"scientific_execution_observed":False,"status":"SOURCE_ONLY_ROOT_TRANSPORT_REVIEW_PENDING"}
freeze_pin=write(root/"TRANSPORT_SOURCE_FREEZE_V1.json",(json.dumps(freeze,sort_keys=True,indent=2)+"\n").encode())
after={name:ident(Path(name).read_bytes()) for name in before}
if before!=after:raise ValueError("parent source changed")
candidate={"schema":"hepta.copy-catalog-transport-candidate.v1","status":"SOURCE_ONLY_ROOT_REVIEW_PENDING","transport_freeze":{"path":str(root/"TRANSPORT_SOURCE_FREEZE_V1.json"),**freeze_pin},"active_files":rows,"parent_identities":parent_pin,"derivation_patch":patch,"scientific_imports":0,"model_calls":0,"native_calls":0,"new_data_preparations":0,"root_final_execution_gate_required":True,"science_source_freeze_sha256":"57eb3ed6941be25031cd1b05297313d66882bfb1d11f814bc793f73dc902debe","original_input_manifest_sha256":"a01ae7bc5bc9d0c56c8852f65e7f8c1824d29d0473c5ca5b464ad23e3d1b3d19","review_limitations_carried_in_config":True,"originals_before":before,"originals_after":after}
cand_pin=write(root/"TRANSPORT_CANDIDATE_V1.json",(json.dumps(candidate,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps({"passed":True,"source_only":True,"root":str(root),"freeze":freeze_pin,"candidate":cand_pin,"patch":patch,"active_files":rows,"new_scientific_calls":0}))
