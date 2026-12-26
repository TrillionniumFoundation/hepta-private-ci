"""Preparation only: freeze source/pins/argv and full byte retention; never import targets."""
from pathlib import Path
import ast,difflib,hashlib,json,os,stat,zipfile
D=Path("/workspace/scratch/601614ff46a5/neuron_q147_exact_obstruction_source_v1")
OLD=Path("/workspace/scratch/601614ff46a5/neuron_q147_lp_preparation_v2")
JOINT=Path("/workspace/scratch/601614ff46a5/neuron_q147_joint_robust_lp_preparation_v1")
ROOT=Path("/tmp/wsp601614-q147-joint-exact-opposed-rows-execution-20261221-v1")
RET=Path("/tmp/wsp601614-q147-exact-obstruction-preparation-retention-20261221-v1")
KEY="wsp601614-q147-joint-exact-opposed-rows-20261221-v1"
MIB=1048576
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def item(p):return {"path":str(p),**pin(p.read_bytes())}
def write(name,value):
    p=D/name;raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return item(p)
def literal_assignment(path,name):
    tree=ast.parse(path.read_bytes(),filename=str(path))
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(name)
manifest=json.loads((D/"INPUTS_FROZEN.json").read_bytes())
assert manifest["file_count"]==len(manifest["inputs"])==335
assert sum(x["bytes"] for x in manifest["inputs"].values())==32821034
assert not ROOT.exists()
claim=ROOT.with_name(ROOT.name+".claim.json");assert not claim.exists()
assert (D/"METHOD_SOURCE_ONLY_ZH.md").is_file()
# One source-text wording cleanup, not an algorithm change.
method=(D/"METHOD_SOURCE_ONLY_ZH.md").read_text()
method=method.replace("输出，最多3份","每层最多一份，合计最多3份")
(D/"METHOD_SOURCE_ONLY_ZH.md").write_text(method)
old_method=(D/"ROOT_REVIEWED_METHOD_ZH.md").read_text()
(D/"METHOD_FINAL_ASSEMBLY.diff").write_text("".join(difflib.unified_diff(old_method.splitlines(True),method.splitlines(True),
        fromfile="root_reviewed/METHOD_SOURCE_ONLY_ZH.md",tofile="final/METHOD_SOURCE_ONLY_ZH.md")))
limits=literal_assignment(D/"run_obstruction.py","LIMITS")
parent_limits=json.loads((JOINT/"PARENT_LIMITS_FROZEN.json").read_bytes())
parent_limits.update(parent_cpu_hard_until_spawn=19,parent_wall_seconds=40,
    parent_AS_hard_until_spawn=512*MIB,child_cpu_soft=15,child_cpu_hard=16,
    child_wall_seconds=25,child_AS_bytes=512*MIB,worker_alarm_seconds=23,
    cooperative_cpu_seconds=12,raw_work_bytes=34*MIB)
write("PARENT_LIMITS_FROZEN.json",parent_limits)
sources={name:item(D/"source"/(name+".py")) for name in
         ("opposed_rows","obstruction_codec","bind_saved_lp","verify_support","obstruction_pages")}
sources["lp_runtime"]=item(OLD/"source/lp_runtime.py")
for name,p in sources.items():ast.parse(Path(p["path"]).read_bytes(),filename=p["path"])
for p in (D/"run_obstruction.py",D/"run_once.py"):ast.parse(p.read_bytes(),filename=str(p))
inventory_pin=item(OLD/"RUNTIME_FILES_FROZEN.json")
inventory=json.loads(Path(inventory_pin["path"]).read_bytes())
assert inventory["file_count"]==len(inventory["files"])==4141
profile_old=json.loads((JOINT/"RUNTIME_PROFILE_FROZEN.json").read_bytes())
profile=dict(profile_old)
profile["task_source_paths"]=sorted([v["path"] for v in sources.values()]+[str(D/"run_obstruction.py")])
profile["new_contract_runtime_use"]="Only unchanged environment/fenv and exact module/map check; import_numeric never called."
profile["threadpoolctl_adapter"]="Not called in this diagnostic; prior inventory retained without a new numerical package import."
write("RUNTIME_PROFILE_FROZEN.json",profile)
write("RUNTIME_PROFILE_DELTA.json",{k:{"before":profile_old.get(k),"after":profile.get(k)}
      for k in set(profile_old)|set(profile) if profile_old.get(k)!=profile.get(k)})
capacity={"group_and_constant_records_combined_max":18545,"each_record_max_bytes":1024,
 "group_and_constant_combined_bytes":18990080,"support_original_files_max":3,
 "support_proof_files_max":3,"support_file_max_bytes":262144,
 "support_combined_max_bytes":1572864,"ordinary_other_metadata_allowance_bytes":4*MIB,
 "ordinary_analytic_max_bytes":24757248,"ordinary_writer_cap_bytes":30*MIB,
 "terminal_reserved_bytes":2*MIB,"scientific_writer_total_cap_bytes":32*MIB,
 "raw_work_with_stdout_stderr_cap_bytes":34*MIB,"frozen_original_inputs_bytes":32821034,
 "archive_cap_bytes":80*MIB,"minimum_output_volume_free_bytes":192*MIB,
 "file_bytes_max":MIB,"scientific_files_max":2048,
 "normalized_number_encoding":"hex integer numerator/denominator for independently checked proof sums",
 "no_inputs_or_old_outputs_deleted":True}
assert capacity["ordinary_analytic_max_bytes"]<30*MIB
write("OUTPUT_CAPACITY_PLAN.json",capacity)
protocol={"schema":"Q147-exact-opposed-protocol-v1","key":KEY,"scientific_output":str(ROOT/"work/scientific"),
 "worker":item(D/"run_obstruction.py"),"sources":sources,
 "runtime_profile":item(D/"RUNTIME_PROFILE_FROZEN.json"),"runtime_inventory":inventory_pin,
 "inputs_manifest":item(D/"INPUTS_FROZEN.json"),"inputs":manifest["inputs"],"limits":limits,
 "method":item(D/"METHOD_SOURCE_ONLY_ZH.md"),"output_capacity":capacity,
 "problem":{"producer_key":manifest["producer_scientific_key"],
  "rows":{"old_original":13165,"new_original":5086,"box_lower":147,"box_upper":147,"total":18545},
  "row_order":["old_original_active","new_root_comparisons","lower147_by_coordinate","upper147_by_coordinate"],
  "layers":{"O":"original RHS with original new strict","E":"original RHS + saved reserve, closed tau0",
            "D":"retained directed-F64 RHS, closed tau0"},
  "unit_infinity_norm_required_for_every_nonzero_normal":True,
  "same_strongest_bound_strict_flag":"OR; representative must itself have OR flag",
  "supports":"one deterministic constant or strongest-bound pair per layer; all rows/groups still scanned",
  "all_proportional_directions_covered_only_after_unit_gate":True,
  "no_support_proves_feasibility":False,"saved_solver_marginals":None,
  "old_scalar_gate_recomputation":False,"RN_reserve_products_recomputed":False,
  "new_solver_candidate_Actor_DP_native_training":0},
 "runtime_use":{"numerical_package_imports":0,"source_execution":"ModuleType plus compile with real pinned origin; no package lookup",
  "unchanged_prior_runtime_guard":True,"current_PID_maps_alias_explicit":True,
  "fenv_calls":"metadata at entry and ending only; no mode changes","hash_seed_claimed":False},
 "output_contract":{"always":"cost/counters, partial complete files, RESULT and ENTRY when resources permit",
  "success":"all18545 scan, complete direction/constant streams and up to3 independently verified raw supports",
  "no_support":"scientifically complete narrow diagnostic may remain unresolved",
  "failure":"retain all actual prefixes; no automatic retry"},
 "scientific_dispatch_authority":"root only after exact source/contract review"}
protocol_pin=write("PROTOCOL_FROZEN.json",protocol)
files=[]
def addfile(name,p):files.append({"name":name,**p})
for name,p in manifest["inputs"].items():addfile("input/"+name,p)
for name,p in sources.items():addfile("source/"+name+".py",p)
for name in ("run_obstruction.py","run_once.py","RUNTIME_PROFILE_FROZEN.json",
             "INPUTS_FROZEN.json","PROTOCOL_FROZEN.json","METHOD_SOURCE_ONLY_ZH.md"):
    addfile("control/"+name,item(D/name))
addfile("control/RUNTIME_FILES_FROZEN.json",inventory_pin)
assert len({v["name"] for v in files})==len(files)
child_argv=[profile["python"]["path"],"-I","-S","-B","-u",str(D/"run_obstruction.py"),
            protocol_pin["path"],protocol_pin["sha256"],str(ROOT/"work/scientific")]
envelope={"schema":"Q147-exact-opposed-local-envelope-v1","scientific_key":KEY,
 "execution_root":str(ROOT),"claim_path":str(claim),"scientific_output":str(ROOT/"work/scientific"),
 "runner":item(D/"run_once.py"),"worker":protocol["worker"],"protocol":protocol_pin,
 "interpreter":profile["python"],"child_argv":child_argv,"files":files,"file_count":len(files),
 "limits":parent_limits,"prior_completed_joint_LP_not_replayed":True,
 "new_task":"bounded exact saved-row diagnosis only; no solver or candidate",
 "physical_venue":"current-session local executor","provider_attestation":False}
env_pin=write("LOCAL_ENVELOPE_FROZEN.json",envelope)
request={"cmd":" ".join([profile["python"]["path"],"-I","-S","-B",str(D/"run_once.py"),
                        env_pin["path"],env_pin["sha256"]]),
         "workdir":"/","shell":"/bin/bash","login":False,"max_output_tokens":3000,"yield_time_ms":1000}
request_pin=write("UNIQUE_REQUEST.json",request)
# Byte-only preflight. No target module imports, F64 unpack or Fraction construction.
verified=[]
for x in files:
    p=Path(x["path"]);b=p.read_bytes();st=p.stat()
    assert p.resolve()==p and not p.is_symlink() and pin(b)=={k:x[k] for k in ("bytes","sha256")}
    assert stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1
    verified.append({"name":x["name"],"path":str(p),**pin(b)})
runtime_bytes=0
for x in inventory["files"]:
    p=Path(x["path"]);b=p.read_bytes();st=p.stat()
    assert p.resolve()==p and pin(b)=={k:x[k] for k in ("bytes","sha256")}
    assert (st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))==(x["uid"],x["gid"],x["mode"])
    runtime_bytes+=len(b)
free=os.statvfs("/tmp");free_bytes=free.f_bavail*free.f_frsize
assert free_bytes>=192*MIB
review={"schema":"Q147-exact-opposed-preparation-byte-review-v1","all_source_input_pins_exact":True,
 "files":verified,"file_count":len(files),"bytes":sum(x["bytes"] for x in files),
 "runtime_files":4141,"runtime_bytes":runtime_bytes,"runtime_all_original_bytes_and_metadata":True,
 "target_imports":0,"F64_coefficient_or_Fraction_decodes":0,"solver_calls":0,
 "scientific_claim_absent":not claim.exists(),"scientific_execution_root_absent":not ROOT.exists(),
 "output_volume_available_bytes":free_bytes}
review_pin=write("COMPLETE_SOURCE_INPUT_BYTE_REVIEW.json",review)
ready={"schema":"Q147-exact-opposed-ready-source-only-v1","scientific_key":KEY,
 "status":"SOURCE_ONLY_READY_FOR_ROOT_UNIQUE_DISPATCH","worker":protocol["worker"],
 "runner":envelope["runner"],"protocol":protocol_pin,"envelope":env_pin,"request":request_pin,
 "sources":sources,"inputs_manifest":protocol["inputs_manifest"],"input_file_count":335,
 "input_bytes":32821034,"runtime_profile":protocol["runtime_profile"],"runtime_inventory":inventory_pin,
 "method":protocol["method"],"byte_review":review_pin,"parent_limits":parent_limits,
 "scientific_limits":limits,"source_changes":{"core":"support-order wording only; algorithm unchanged",
   "pages":"ordinary/terminal total caps62/64MiB to30/32MiB",
   "parent":"identity and explicit smaller child/parent limits; no lifecycle changes",
   "runtime":"unchanged exact source; numeric-import branch not called"},
 "preparation_only":{"AST_parses":True,"target_imports":0,"numeric_scans":0,"solver_calls":0},
 "dispatch_is_root_only":True,"no_automatic_retry":True}
write("READY_FOR_ROOT_REVIEW.json",ready)
RET.mkdir(mode=0o700,exist_ok=False)
archive=RET/"Hepta_Q147_Exact_Opposed_Diagnostic_Frozen_Preparation_20261221.private.zip"
entries={}
for p in sorted(D.rglob("*")):
    if p.is_file():
        entries["preparation/"+str(p.relative_to(D))]=p
for x in files:entries["original/"+x["name"]]=Path(x["path"])
member_pins=[]
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
    for name,p in entries.items():
        b=p.read_bytes();z.writestr(name,b);member_pins.append({"name":name,**pin(b)})
raw=archive.read_bytes()
with zipfile.ZipFile(archive) as z:
    assert set(z.namelist())==set(entries) and len(z.namelist())==len(entries)
    for x in member_pins:assert pin(z.read(x["name"]))=={k:x[k] for k in ("bytes","sha256")}
retention={"archive":{"path":str(archive),**pin(raw)},"members":member_pins,
 "members_count":len(entries),"full_readback_passed":True,"scientific_calls":0}
write("PREPARATION_RETENTION_BYTE_REVIEW.json",retention)
print(json.dumps({"ready":item(D/"READY_FOR_ROOT_REVIEW.json"),"request":request_pin,
 "protocol":protocol_pin,"envelope":env_pin,"files":len(files),"input_bytes":32821034,
 "closure_bytes":review["bytes"],"runtime_bytes":runtime_bytes,
 "archive":retention["archive"],"archive_members":len(entries),"scientific_calls":0},sort_keys=True))

