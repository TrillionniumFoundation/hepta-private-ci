"""Preparation only: verify/copy existing bytes, AST parse, freeze proposal; no worker import."""
from pathlib import Path
import ast,hashlib,json,os,shutil,sys,time
ROOT=Path("/tmp/wsp601614-complete2-ck-preparation-20261218-v1")
WS=Path("/workspace/scratch/601614ff46a5")
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,obj):
    b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def pin(path,role):b=path.read_bytes();return dict(path=str(path),role=role,bytes=len(b),sha256=sha(b))
prior=json.loads((ROOT/"PRIOR_TWO_INPUTS.json").read_bytes())
inputs=[];ledger=[];worlds=[];(ROOT/"inputs").mkdir(exist_ok=False)
for row in prior:
    tag=row["world"]
    sources=[
      (WS/"research_tmp/exposed17_incremental_values_20261218_v1/inputs/worlds"/(tag+".tar.gz"),row["world_archive"],tag+"_archive",tag+".tar.gz"),
      (WS/"research_tmp/fresh128_envelope17_preparation_20261218_v1/verified_originals/output"/(tag+".ENVELOPE.private.json.gz"),row["envelope_states"],tag+"_envelope",tag+".ENVELOPE.private.json.gz"),
    ]
    plan=WS/"research_tmp/exposed17_viability_preparation_20261218_v1/verified_originals/output/planning"/(tag+".SQ.json.gz")
    psha={"iid_17":"acdccadec787e78a8fa256f92cf2235a6adaba1a35c186bb039939374ee153bc","iid_60":"0f98d982efe0e52d84bfb16150f78326bf8fddae2653d4cbe08cd52810d81209"}[tag]
    plen={"iid_17":563,"iid_60":552}[tag]
    sources.append((plan,{"bytes":plen,"sha256":psha},tag+"_prior_plan",tag+".prior.SQ.json.gz"))
    pp=WS/"research_tmp/exposed17_viability_preparation_20261218_v1/verified_originals/output/policies"/(tag+".SQ.uint8")
    ppsha={"iid_17":"4e21edbd6f42b25ad29e5f0f0f76afc64c6ef619f37b582343711a40838dcd02","iid_60":"4b97e930bd82f74864ad0ffca992a6f6e91d2bd94f8ef3aaabcf32ee070f658f"}[tag]
    sources.append((pp,{"bytes":row["states"],"sha256":ppsha},tag+"_prior_policy",tag+".prior.SQ.uint8"))
    for source,expected,role,name in sources:
        assert source.is_file() and not source.is_symlink()
        a=source.stat();b=source.read_bytes();z=source.stat()
        assert(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns)
        assert(len(b),sha(b))==(expected["bytes"],expected["sha256"])
        dest=ROOT/"inputs"/name
        with dest.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
        assert dest.read_bytes()==b
        inputs.append(pin(dest,role));ledger.append(dict(source_path=str(source),destination_path=str(dest),bytes=len(b),sha256=sha(b)))
    worlds.append(dict(world=tag,states=row["states"],root=0,index=int(tag[-2:]),
      root_global_state={"iid_17":7533,"iid_60":26371}[tag],
      prior_root_action={"iid_17":4,"iid_60":5}[tag],signature_sha256=row["signature_sha256"],
      prior_class_counts=row["prior_class_counts"],archive_role=tag+"_archive",
      envelope_role=tag+"_envelope",prior_plan_role=tag+"_prior_plan",prior_policy_role=tag+"_prior_policy"))
source=WS/"repos/wsp_delivery/qualification/wsp_closed31_hcapture_merge2272_20261218_6016/output/COMBINED2272_ROW_IDENTITIES.json"
b=source.read_bytes();assert(len(b),sha(b))==(197542,"054ed274ef2cab13e99f65fed794bec613385179363d7c85b2c952445c1e8cb5")
dest=ROOT/"inputs/COMBINED2272_ROW_IDENTITIES.json"
with dest.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
inputs.append(pin(dest,"combined2272_identities"))
ledger.append(dict(source_path=str(source),destination_path=str(dest),bytes=len(b),sha256=sha(b)))
sources=[]
for name,role in [("source/complete_two_ck.py","worker"),("source/fixed_value_core.py","original_fixed_value_core"),("launch_once.py","launcher")]:
    path=ROOT/name;ast.parse(path.read_bytes());sources.append(pin(path,role))
assert sources[1]["sha256"]=="b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
python=Path(sys.executable).resolve()
protocol={
"schema":"hepta.complete-two-root-ck-protocol.v1",
"request_identity":"wsp601614-complete2-ck-20261218-v1",
"execution_root":"/tmp/wsp601614-complete2-ck-execution-20261218-v1",
"new_execution_requires_parent_review":True,
"python":{"resolved_path":str(python),"sha256":sha(python.read_bytes()),"version":sys.version},
"cpu_affinity":min(os.sched_getaffinity(0)),
"budget":{"CPU_seconds_hard":10,"wall_seconds_shared":20,"AS_bytes":512<<20,"cpu_affinity_count":1,"minimum_free_bytes":32<<20,"output_bytes_max":16<<20},
"counts_max":{"worlds":2,"states":1010,"Boolean_passes":2,"Boolean_state_updates":1010,"Boolean_action_tests":6060,"Boolean_successor_tests":16104,"law_graphs_validated":4,"all_action_edges_validated":16104,"saved_advantage_sign_checks":12120,"policy_vectors":2,"policy_words":1010,"union_closure_traversals":2,"separate_fixed_law_closures":4,"new_Actor":0,"new_head":0,"new_H":0,"new_value_DP":0,"new_solver":0,"new_backward":0,"new_weights":0,"new_native":0,"new_worlds":0,"new_entropy":0},
"selection":{"existing_rule_reused":"BP4 if eligible in complete C_K; otherwise minimum action ID","root_terminal_shortcut":False,"root_forced_WAIT":False,"off_constructed_closure":"preserve saved BP4","other_worlds_unchanged":True,"new_values_for_selection":False,"predeclared_missing_H_scope":"union of separately computed fixed-law root closures; switching-support closure also reported"},
"scope":{"value_claim":"separate fixed-law root and constructed switching-support closure envelope lower bounds by existing finite-DAG proof, no new value recurrence","new_shared_weight_result":False,"previous2272_infeasibility_unchanged":True,"new_Boolean_not_called_zero_DP":True,"offline_exposed_design_only":True},
"reference_model_sha256":"1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134",
"original_commit":"dc143b1edb197e07dc3d3c03444af6cb1e0eb05b",
"original_viability_source_git_blob":"91696b3ceab1f4e48311ac13f86a19ccd16b0fa3",
"original_value_core_git_blob":"7f1e94cfa3d78188ea6127893acde8cd15fac72e",
"method":pin(ROOT/"METHOD_FROZEN_ZH.md","method"),
"sources":sources,"inputs":inputs,"worlds":worlds}
assert not Path(protocol["execution_root"]).exists()
write(ROOT/"PREPARATION_INPUT_RECOVERY.json",{"files":ledger,"input_world_generation":0,"new_Boolean_DP":0,"new_value_DP":0,"new_Actor":0,"new_solver":0,"origin":"Existing local exact copies; no Library fetch needed for these nine files."})
write(ROOT/"PROTOCOL_FROZEN.json",protocol)
ppin=pin(ROOT/"PROTOCOL_FROZEN.json","protocol")
request={"argv":[str(python),"-I","-B",str(ROOT/"launch_once.py"),str(ROOT/"PROTOCOL_FROZEN.json"),ppin["sha256"]],"execution_root":protocol["execution_root"],"status":"FROZEN_NOT_LAUNCHED","new_science_calls":0}
write(ROOT/"REQUEST_FROZEN.json",request)
ready={"root":str(ROOT),"protocol":ppin,"sources":sources,"input_files":len(inputs),"input_bytes":sum(x["bytes"] for x in inputs),"worlds":[{"world":x["world"],"states":x["states"]} for x in worlds],"AST_sources_checked":3,"new_Boolean_DP":0,"new_Actor":0,"new_solver":0,"new_value_DP":0,"execution_root_exists":False,"tmp_free_bytes":shutil.disk_usage(ROOT).free}
write(ROOT/"READY_FOR_ROOT.json",ready)
print(json.dumps(ready,sort_keys=True))
