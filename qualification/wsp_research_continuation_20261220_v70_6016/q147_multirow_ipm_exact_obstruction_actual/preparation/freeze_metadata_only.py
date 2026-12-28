"""BYTE/AST/JSON-METADATA ONLY. Never import any target module or numerical package."""
from pathlib import Path
import ast,copy,hashlib,json,os,stat,zipfile,io,gzip,difflib
P=Path("/home/agent/wsp601614-q147-multirow-ipm-preparation-20261221-v1")
DS=Path("/workspace/scratch/601614ff46a5/neuron_q147_multiline_obstruction_proposal_v1")
DS_ACTUAL=Path("/home/agent/wsp601614-q147-multirow-farkas-execution-20261221-v1")
DS_CLOSE=Path("/home/agent/wsp601614-q147-multirow-closeout-20261221-v1")
D=Path("/workspace/scratch/601614ff46a5/neuron_q147_exact_obstruction_source_v1")
OLD=Path("/workspace/scratch/601614ff46a5/neuron_q147_lp_preparation_v2")
J=Path("/workspace/scratch/601614ff46a5/neuron_q147_joint_robust_lp_preparation_v1")
A=Path("/tmp/wsp601614-q147-joint-exact-opposed-rows-execution-20261221-v1")
C=Path("/tmp/wsp601614-q147-exact-opposed-closeout-20261221-v1")
EXEC=Path("/home/agent/wsp601614-q147-multirow-ipm-farkas-execution-20261221-v1")
KEY="wsp601614-q147-multirow-ipm-farkas-20261221-v1"
def need(x,m):
    if not x:raise ValueError(m)
def enc(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def info(p):
    p=Path(p);b=p.read_bytes()
    return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def identity(x):return {k:x[k] for k in ("bytes","sha256")}
def same(b,p):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}==identity(p)
def put(name,value):
    b=value if type(value) is bytes else enc(value);p=P/name
    if p.exists():need(p.read_bytes()==b,"existing different metadata "+name)
    else:
        with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return info(p)
base=json.loads((D/"INPUTS_FROZEN.json").read_bytes())
inputs=dict(base["inputs"])
inputs["base/INPUTS_FROZEN.json"]=info(D/"INPUTS_FROZEN.json")
for name in ("RESULT","ENTRY_RESULT","OUTPUT_INDEX"):
    inputs["prior/"+name+".json"]=info(A/"work/scientific"/(name+".json"))
inputs["prior/PROCESS_RECEIPT.json"]=info(A/"PROCESS_RECEIPT.json")
inputs["prior/PROTOCOL_FROZEN.json"]=info(D/"PROTOCOL_FROZEN.json")
inputs["prior/COMPLETE_BYTE_REVIEW.json"]=info(C/"COMPLETE_BYTE_REVIEW.json")
inputs["prior/run_obstruction.py"]=info(D/"run_obstruction.py")
inputs["prior/opposed_rows.py"]=info(D/"source/opposed_rows.py")
inputs["identity/ORIGINAL_PROVENANCE.zip"]=info("/tmp/wsp601614-q147-lp-byte-inputs-v3/ORIGINAL_PROVENANCE.zip")
inputs["identity/support_contract.py"]=info("/workspace/scratch/601614ff46a5/neuron_corewsp_recovery_v56/envelope177_input_provenance_v1/source_originals/old_preparation/source/support_contract.py")
inputs["identity/compile_same_q147_rows.py"]=info("/workspace/scratch/601614ff46a5/wsp_v57_recovery/anchor_source_recovery_v1/common_actual_selected/execution/work/wsp601614-q147-same939b-common-20261220-v1/source/compile_same_q147_rows.py")
for name in ("RESULT","ENTRY_RESULT","OUTPUT_INDEX","DUAL_ACTUAL_PROBLEM",
             "DUAL_SOLVER_RETURN_ORIGINAL","COST_AND_COUNTS"):
    inputs["baseline_DS/"+name+".json"]=info(DS_ACTUAL/"work/scientific"/(name+".json"))
inputs["baseline_DS/PROCESS_RECEIPT.json"]=info(DS_ACTUAL/"PROCESS_RECEIPT.json")
inputs["baseline_DS/COMPLETE_BYTE_REVIEW.json"]=info(DS_CLOSE/"COMPLETE_BYTE_REVIEW.json")
for name,p in inputs.items():
    b=Path(p["path"]).read_bytes();s=Path(p["path"]).stat()
    need(same(b,p) and Path(p["path"]).resolve()==Path(p["path"])
         and stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1
         and not s.st_mode&0o022 and len(b)<=4*1048576,"unchanged ordinary input "+name)
inputs_pin=put("INPUTS_FROZEN.json",{
 "schema":"Q147-multirow-input-contract-v1","inputs":inputs,"base_input_contract":base,
 "file_count":len(inputs),"bytes":sum(x["bytes"] for x in inputs.values()),
 "original_rows_or_Fraction_or_solver_decoded_during_freeze":False})
sources={n:info(D/"source"/(n+".py")) for n in ("obstruction_codec","opposed_rows","bind_saved_lp")}
sources["single_lp"]=info(OLD/"source/single_lp.py")
sources["lp_runtime"]=info(OLD/"source/lp_runtime.py")
for n in ("bind_multirow","exact_support","verify_farkas","lp_pages"):
    sources[n]=info(DS/"source"/(n+".py"))
for n in ("dual_proposer","baseline_ds_identity"):
    sources[n]=info(P/"source"/(n+".py"))
worker=info(P/"run_multirow.py");runner=info(P/"run_once.py")
for item in list(sources.values())+[worker,runner]:
    ast.parse(Path(item["path"]).read_bytes(),filename=item["path"])
tree=ast.parse(Path(worker["path"]).read_bytes())
assign={n.targets[0].id:n.value for n in tree.body if isinstance(n,ast.Assign)
        and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
phase_limits=ast.literal_eval(assign["PHASE_CPU"])
class ReplacePhase(ast.NodeTransformer):
    def visit_Name(self,node):
        if node.id=="PHASE_CPU":return ast.parse(repr(phase_limits),mode="eval").body
        return node
limits=ast.literal_eval(ReplacePhase().visit(copy.deepcopy(assign["LIMITS"])))
need(ast.literal_eval(assign["KEY"])==KEY,"source key literal")
old_protocol=json.loads((DS/"PROTOCOL_FROZEN.json").read_bytes())
need(limits==old_protocol["limits"],"same full scientific resource and operation limits")
need({k:sources[k] for k in old_protocol["sources"] if k!="dual_proposer"}==
     {k:v for k,v in old_protocol["sources"].items() if k!="dual_proposer"},
     "all nine other helper sources unchanged")
profile_path=Path(old_protocol["runtime_profile"]["path"])
profile=json.loads(profile_path.read_bytes())
profile["task_source_paths"]=sorted({item["path"] for item in sources.values()}|{worker["path"]})
profile_pin=put("RUNTIME_PROFILE_FROZEN.json",profile)
profile_diff="".join(difflib.unified_diff(profile_path.read_text().splitlines(True),
        (P/"RUNTIME_PROFILE_FROZEN.json").read_text().splitlines(True),
        fromfile=str(profile_path),tofile=str(P/"RUNTIME_PROFILE_FROZEN.json")))
put("RUNTIME_TASK_PATHS_ONLY.diff",profile_diff.encode())
inventory_pin=old_protocol["runtime_inventory"]
inventory=json.loads(Path(inventory_pin["path"]).read_bytes())
need(same(Path(inventory_pin["path"]).read_bytes(),inventory_pin),"original whole runtime manifest")
runtime_bad=[]
for item in inventory["files"]:
    p=Path(item["path"]);s=p.stat()
    if not(same(p.read_bytes(),item) and s.st_uid==item["uid"] and s.st_gid==item["gid"]
           and stat.S_IMODE(s.st_mode)==item["mode"] and not s.st_mode&0o022):
        runtime_bad.append(str(p))
need(not runtime_bad,"actual runtime has changed")
with zipfile.ZipFile(inputs["identity/ORIGINAL_PROVENANCE.zip"]["path"]) as z:
    raw={n:z.read("parents/"+n+".json") for n in ("cases","original_binding","e6_protocol","e6_intent")}
meta={k:json.loads(v) for k,v in raw.items()}
need(same(raw["cases"],meta["original_binding"]["cases_pin"])
 and same(raw["original_binding"],meta["e6_protocol"]["binding_pin"])
 and same(raw["e6_protocol"],meta["e6_intent"]["protocol"])
 and identity(inputs["identity/support_contract.py"])==identity(meta["e6_protocol"]["source_pins"]["support_contract.py"]),
 "original actual case/offset-source identity chain")
with zipfile.ZipFile(inputs["common/COMMON_REST.zip"]["path"]) as z:
    contract=z.read("original/SHARED_EXACT_CONTRACT.zip")
with zipfile.ZipFile(io.BytesIO(contract)) as z:
    oldraw=z.read("OLD_GROUP_CHOICES.json");newraw=z.read("NEW_WITNESSES_BEFORE_LP.private.json.gz")
    common=json.loads(z.read("CONTRACT.json"))
for n,b in (("OLD_GROUP_CHOICES.json",oldraw),("NEW_WITNESSES_BEFORE_LP.private.json.gz",newraw)):
    need(same(b,meta["original_binding"]["retained_gate_pins"][n]),"common/177 same group bytes")
compile_pin=[x for x in common["source_files"] if x["name"]=="compile_same_q147_rows.py"]
need(len(compile_pin)==1 and identity(compile_pin[0])==identity(inputs["identity/compile_same_q147_rows.py"]),"original compiler bytes")
cases=meta["cases"]["cases"];groups=json.loads(oldraw);fresh=json.loads(gzip.decompress(newraw))
need(len(cases)==177 and len(groups)==8202 and len(fresh)==4448,"fixed metadata axes")
need(all(g["members"]==sorted(set(g["members"])) for g in groups),"original old member ordering")
need(all(g["members"]==[list(v) for v in sorted(set(map(tuple,g["members"])))] for g in fresh),"original fresh member ordering")
offsets=[];off=0
for i,c in enumerate(cases[:33]):
    need(c["world_index"]==i and c["source_group"]=="old33","original33 order")
    offsets.append(off);off+=c["states"]
need(off==13452 and sum(c["states"] for c in cases[33:49])==7140,"same original axis extents")
schema_review=put("SOURCE_SCHEMA_AND_RUNTIME_BYTE_REVIEW.json",{
 "status":"BYTE_AST_AND_JSON_IDENTITY_ONLY_PASS","target_imports":0,"solver_calls":0,
 "coefficient_F64_or_RHS_Fraction_decodes":0,"models_forward_DP":0,
 "inputs":len(inputs),"input_bytes":sum(x["bytes"] for x in inputs.values()),
 "runtime_files":len(inventory["files"]),"runtime_bytes":sum(x["bytes"] for x in inventory["files"]),
 "runtime_mismatches":runtime_bad,"old_offsets":offsets,
 "old_group_records":len(groups),"fresh_group_records":len(fresh),
 "old_CASE_and_COMMON_group_pins_equal":True,
 "original_support_source":inputs["identity/support_contract.py"],
 "original_compiler_source":inputs["identity/compile_same_q147_rows.py"],
 "numeric_problem_evaluated":False})

capacity={
 "dual_problem":148*18545*8+18545*8+148*8,"sole_lambda_and_indices":18545*12,
 "solver_return_arrays":2*1048576,"raw_selected_rows_twice":2*148*16384,
 "pivots":148*24576,"weights":148*33792,"adjoints":147*33792,
 "contributions":148*102400,"group_contexts":1048576,
 "ordinary_metadata":2*1048576,"events":512*1024,"terminal":2*1048576}
need(sum(capacity.values())==63804436 and sum(capacity.values())<64*1048576,"static complete output capacity")
protocol={
 "schema":"Q147-multirow-Farkas-protocol-v1","key":KEY,
 "worker":worker,"sources":sources,"inputs":inputs,"inputs_manifest":inputs_pin,
 "runtime_inventory":inventory_pin,"runtime_profile":profile_pin,
 "method":info(P/"METHOD_SOURCE_ONLY_ZH.md"),
 "integration_method":info(P/"INTEGRATION_AND_RESOURCE_CONTRACT_ZH.md"),
 "scientific_output":str(EXEC/"work/scientific"),"limits":limits,
 "output_capacity":{"channels":capacity,"sum_complete_bytes":sum(capacity.values()),
     "hard_worker_bytes":64*1048576,"single_file_bytes":1048576,"max_worker_files":1536,
     "actual_partial_writes_counted":True,"uncompleted_or_overcap_proof_is_failure":True},
 "problem":{"rows":18545,"old_active":13165,"new":5086,"boxes":294,
     "variables":"lambda18545, not new Q147 or model parameters","equalities":148,
     "numerical_layer":"D","numerical_calls":1,"method":"highs-ipm",
     "options":{"presolve":True,"time_limit":20.0,"maxiter":1000,
       "primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,
       "threads":1,"random_seed":0,"run_crossover":"on","ipm_optimality_tolerance":1e-8},
     "positive_float_support":"all strict positives from sole complete finite vector; cap148",
     "negative_float_returns_retained":True,"exact_pivot":"first eligible nonzero",
     "independent_original_byte_decoding":True,"old_one_two_row_scan_repeated":False,
     "original_B49_body_boxes_margins_reserves_unchanged":True,
     "no_new_Actor_DP_candidate_training_H_or_reserve_products":True,
     "Fresh6_read":False},
 "method_comparison":{"baseline_DS_key":old_protocol["key"],
     "old_DS_result_or_cost_changed":False,"old_DS_rerun":False,
     "numerical_array_identity_gate_before_call":True,"matching_array_count":150,
     "public_nit_source_rule":"simplex_nit or ipm_nit",
     "public_crossover_nit_retained":True,"maxiter_excludes_crossover":True,
     "same_limits_not_same_iteration_work":True,"hidden_internal_counts_not_invented":True,
     "installed_official_interface_audit":info(P/"SCIPY_OFFICIAL_INTERFACE_AUDIT.json")},
 "scientific_dispatch_authority":"root-only after full review",
 "resource_scope":"new bounded exact obstruction question; no old job replay",
 "runtime_use":"original4141 pins; ordinary NumPy/SciPy imports and explicit pinned-libc cache adapter",
 "output_contract":["whole numeric dual problem","whole sole return including negative words",
     "primary original support bytes","all completed pivot traces","all exact weight records",
     "independent original support bytes","147 adjoints","O/E/D contributions and strict mass",
     "source-linked complete group memberships","partial costs/errors","full parent wait4 and archive"]}
protocol_pin=put("PROTOCOL_FROZEN.json",protocol)
parent_tree=ast.parse(Path(runner["path"]).read_bytes())
parent_limits=[]
for node in ast.walk(parent_tree):
    if isinstance(node,ast.Compare) and isinstance(node.left,ast.Subscript):
        if isinstance(node.left.value,ast.Name) and node.left.value.id=="env" and \
           isinstance(node.left.slice,ast.Constant) and node.left.slice.value=="limits":
            parent_limits.append(ast.literal_eval(node.comparators[0]))
need(len(parent_limits)==1,"literal parent limits")
files=[]
for name,item in sources.items():files.append({"name":"source/"+name+".py",**item})
files.append({"name":"control/run_multirow.py",**worker})
files.append({"name":"control/run_once.py",**runner})
for name in ("INPUTS_FROZEN.json","RUNTIME_PROFILE_FROZEN.json","METHOD_SOURCE_ONLY_ZH.md",
             "INTEGRATION_AND_RESOURCE_CONTRACT_ZH.md","PROPOSAL_SOURCE_ONLY.json",
             "PROTOCOL_FROZEN.json","PARENT_IDENTITY_ONLY.diff","DUAL_DS_TO_IPM_SOURCE.diff",
             "WORKER_DS_TO_IPM_SOURCE.diff","INTEGRATION_METHOD_ONLY.diff",
             "FARKAS_CORE_METHOD_ORIGINAL_ZH.md","SCIPY_OFFICIAL_INTERFACE_AUDIT.json",
             "OFFICIAL_SOURCE_BYTE_PINS.json",
             "RUNTIME_TASK_PATHS_ONLY.diff","SOURCE_ADAPTATION_RECEIPT.json",
             "SOURCE_SCHEMA_AND_RUNTIME_BYTE_REVIEW.json"):
    files.append({"name":"control/"+name,**info(P/name)})
files.append({"name":"control/RUNTIME_FILES_FROZEN.json",**inventory_pin})
for q in sorted((P/"official_source").glob("*.py")):
    files.append({"name":"official_source/"+q.name,**info(q)})
for q in sorted((P/"source_reference_ds").glob("*.py")):
    files.append({"name":"source_reference_ds/"+q.name,**info(q)})
for name,item in inputs.items():files.append({"name":"inputs/"+name,**item})
need(len({x["name"] for x in files})==len(files),"unique frozen archive roles")
need(len(files)+1536+12<=2200,"all files fit parent archive bound")
frozen_bytes=sum(x["bytes"] for x in files)
need(frozen_bytes+66*1048576+4*1048576<=126*1048576,"full frozen+raw+control bound")
interpreter=profile["python"]
child=[interpreter["path"],"-I","-S","-B","-u",worker["path"],protocol_pin["path"],
       protocol_pin["sha256"],str(EXEC/"work/scientific")]
envelope={
 "schema":"q147-multirow-farkas-local-envelope-v1","scientific_key":KEY,
 "venue":"current-session normal local executor; same qualified runtime, /home/agent output volume",
 "execution_root":str(EXEC),"claim_path":str(EXEC)+".claim.json",
 "scientific_output":str(EXEC/"work/scientific"),"interpreter":interpreter,
 "runner":runner,"worker":worker,"protocol":protocol_pin,"child_argv":child,
 "files":files,"file_count":len(files),"frozen_file_bytes":frozen_bytes,
 "limits":parent_limits[0],"dependency_installation":False,
 "root_dispatch_only":True,"automatic_retry":False,
 "not_an_execution_or_release_of_any_historical_cloud_job":True,
 "new_mathematical_problem_preserves_prior_negative_results":True,
 "independent_method_arm_same_Dual_problem":"highs-ipm with crossover"}
envelope_pin=put("LOCAL_ENVELOPE_FROZEN.json",envelope)
import shlex
argv=[interpreter["path"],"-I","-S","-B","-u",runner["path"],
      envelope_pin["path"],envelope_pin["sha256"]]
request={"cmd":" ".join(shlex.quote(x) for x in argv),"workdir":"/","shell":"/bin/bash",
         "login":False,"max_output_tokens":3500,"yield_time_ms":1000}
request_pin=put("UNIQUE_REQUEST.json",request)
v=os.statvfs(EXEC.parent)
observation={"status":"SOURCE_ONLY_NO_DISPATCH","execution_root":str(EXEC),
 "claim_path":str(EXEC)+".claim.json","execution_root_exists":EXEC.exists(),
 "claim_exists":Path(str(EXEC)+".claim.json").exists(),
 "output_volume_available_bytes":v.f_bavail*v.f_frsize,
 "minimum_free_bytes":320*1048576,"output_parent":str(EXEC.parent),
 "output_parent_st_dev":EXEC.parent.stat().st_dev,
 "target_imports":0,"LP_calls":0,"exact_eliminations":0,"coefficient_decodes":0,
 "source_schema_preflight":schema_review}
need(not observation["execution_root_exists"] and not observation["claim_exists"],"new claim and output absent")
need(observation["output_volume_available_bytes"]>=observation["minimum_free_bytes"],"bound space gate met")
observation_pin=put("SOURCE_ONLY_FINAL_OBSERVATION.json",observation)
ready={"schema":"Q147-multirow-final-source-ready-v1","status":"SOURCE_ONLY_READY_FOR_ROOT",
 "scientific_key":KEY,"method":protocol["method"],"integration_method":protocol["integration_method"],
 "protocol":protocol_pin,"envelope":envelope_pin,"request":request_pin,
 "argv":argv,"request_tool":"exec_command","worker":worker,"runner":runner,
 "sources":sources,"runtime_profile":profile_pin,"runtime_inventory":inventory_pin,
 "input_manifest":inputs_pin,"inputs_count":len(inputs),
 "input_bytes":sum(x["bytes"] for x in inputs.values()),
 "frozen_file_count":len(files),"frozen_file_bytes":frozen_bytes,
 "runtime_files":len(inventory["files"]),"runtime_bytes":sum(x["bytes"] for x in inventory["files"]),
 "source_only_observation":observation_pin,
 "output_capacity":protocol["output_capacity"],"limits":limits,"parent_limits":parent_limits[0],
 "scientific_dispatches":0,"target_imports":0,"matrix_Fraction_or_LP_executions":0,
 "method_comparison":protocol["method_comparison"],
 "root_exclusive_dispatch":True,"old_failure_and_unresolved_results_unchanged":True}
ready_pin=put("READY_FOR_ROOT_REVIEW.json",ready)
print(json.dumps({"ready":ready_pin,"protocol":protocol_pin,"request":request_pin,
 "inputs":len(inputs),"input_bytes":ready["input_bytes"],"files":len(files),
 "frozen_bytes":frozen_bytes,"runtime_files":ready["runtime_files"],
 "runtime_bytes":ready["runtime_bytes"],"free_bytes":observation["output_volume_available_bytes"],
 "execution_root_absent":not observation["execution_root_exists"],
 "claim_absent":not observation["claim_exists"],"scientific_calls":0},sort_keys=True))


