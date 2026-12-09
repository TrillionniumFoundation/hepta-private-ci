"""Independent readback of retained noncapital qualification bytes; no model imports."""
from pathlib import Path, PurePosixPath
from collections import Counter
from fractions import Fraction
import hashlib, json, os, sys, time
import numpy as np
import torch
def describe(value, path=""):
    if isinstance(value,torch.Tensor):
        return {"type":"tensor","shape":list(value.shape),"dtype":str(value.dtype),"requires_grad":value.requires_grad}
    if isinstance(value,dict):
        if not all(isinstance(k,str) for k in value): raise ValueError("non-string retained dictionary key")
        forbidden={"model","optimizer","state_dict","model_state_dict","optimizer_state_dict","param_groups","exp_avg","exp_avg_sq"}
        if forbidden.intersection(value) or any(k.endswith(".weight") or k.endswith(".bias") for k in value):
            raise ValueError("checkpoint-like keys in "+path)
        return {"type":"dict","fields":{k:describe(v,path+"/"+k) for k,v in sorted(value.items())}}
    if isinstance(value,(list,tuple)):
        return {"type":type(value).__name__,"items":[describe(v,path+"/"+str(i)) for i,v in enumerate(value)]}
    if value is None or type(value) in (str,int,float,bool):
        return {"type":type(value).__name__}
    raise ValueError("unregistered object type in "+path+": "+str(type(value)))

if not __debug__:
    raise RuntimeError("Verification must not run with Python -O")
ROOT = Path("/home/qq/HeptaRuntimeTasks/ndu-joint-gate-qualification-f5db-ai395-v1")
OUT = ROOT / "output"
EXPECTED_RESULT = "a01130867bbfb840eccdf3db3009aa629bf072731d3a43a539505ea7bfea182e"
EXPECTED_ALL = "58cec022061e9c96ed1d47d70bac33eaf4654bce54d80de50a7543425038047f"
EXPECTED_SOURCE = "ba7e59c25c30ade25bafd3131d1ab418474544b09467ab2d08c302a65d96107c"
def require(ok, message):
    if not ok: raise ValueError(message)
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda:stream.read(1<<20),b""): h.update(part)
    return h.hexdigest()
def read(path): return json.loads(path.read_bytes())
def safe(base, name):
    rel=PurePosixPath(name)
    require(not rel.is_absolute() and ".." not in rel.parts and name==rel.as_posix(), "unsafe member")
    p=base/rel
    for q in (p,*list(p.parents)[:len(rel.parts)-1]):
        require(not q.is_symlink(), "symlink member")
    require(p.is_file() and p.stat().st_nlink==1,"nonregular or aliased member")
    return p
def write(path, value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
    d=os.open(path.parent,os.O_RDONLY)
    try: os.fsync(d)
    finally: os.close(d)

require(sha(OUT/"RESULTS.json")==EXPECTED_RESULT,"original result identity")
require(sha(OUT/"ALL_FILES.json")==EXPECTED_ALL,"original inventory identity")
require(sha(ROOT/"candidate/SOURCE_MANIFEST.json")==EXPECTED_SOURCE,"original source identity")
manifest=read(OUT/"ALL_FILES.json")
require(set(manifest)=={"files","file_count","bytes"},"inventory schema")
files=manifest["files"]
actual={p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file() and p.name!="ALL_FILES.json"}
require(actual==set(files),"complete output membership")
for name,row in files.items():
    p=safe(OUT,name)
    require(p.stat().st_size==row["bytes"] and sha(p)==row["sha256"],"original member mismatch: "+name)
require(len(files)==manifest["file_count"]==777,"member count")
require(sum(row["bytes"] for row in files.values())==manifest["bytes"]==22961602,"original byte count")
source=read(ROOT/"candidate/SOURCE_MANIFEST.json")
for name,expected in source["files"].items():
    require(sha(safe(ROOT/"candidate",name))==expected,"frozen source mismatch")
require(len(source["files"])==42,"source closure count")
require(sha(ROOT/"FROZEN_SOURCE.tar.xz")=="01890c568ed301ee97675f251b68843078a19d4a01dedb62acb7468617c39410","source archive")
result=read(OUT/"RESULTS.json"); claim=read(ROOT/"ONE_SHOT_CLAIM.json")
admission=read(OUT/"ADMISSION.json"); rb=read(OUT/"READBACK.json")
require(result["status"]=="complete_actual_noncapital_eight_root_full_QQ_qualification","terminal result")
for key in ("alpha_reserved","candidate_accepted_or_deployed","candidate_chosen_or_replaced_using_qualification","numerical_totality_or_independence_proved"):
    require(result[key] is False,"forbidden scientific claim")
for key in ("capital_updates","new_autograd_calls","optimizer_updates","primary_gate_inputs"):
    require(result[key]==0,"unexpected scientific operation")
require(result["qualifying_fresh_OS_input_blocks"]==1,"OS issue count")
require(result["actual_roots"]=={"callback":8,"parity":6},"root count")
require(claim["candidate"]["run_id"]=="cv_fixed_risk-seed202612091801","candidate identity")
require(claim["candidate"]["model_sha256"]=="c4b12b98227a5d59804e392fec378bfef3102b794a189bf4b099b24855b56e32","model identity")
require(claim["new_neural_calls_before_claim"]==claim["new_qualification_OS_issues_before_claim"]==0,"claim ordering")
require(claim["maximum_qualification_OS_issues"]==1 and claim["alpha_reserved"] is False,"one-use noncapital claim")
require(sha(ROOT/"ONE_SHOT_CLAIM.json")==admission["one_shot_claim_sha256"]=="e23c95e72897ba2a1c1907ecde1c992c4944c363b90a623d7c2716d26164a5e0","claim binding")
links={"actual_restore_sha256":"ACTUAL_RESTORE.json","original_path_parity_sha256":"seed-map-parity/RESULTS.json","readback_sha256":"READBACK.json","actual_block_sha256":"actual-eight-root-block/ACTUAL_BLOCK.json","qualification_freeze_sha256":"QUALIFICATION_FREEZE.json","issued_file_sha256":"actual-eight-root-block/ISSUED.json"}
for key,name in links.items(): require(sha(OUT/name)==result[key],"result link: "+key)
require(result["source_pins"]["source_manifest_sha256"]==EXPECTED_SOURCE,"result source")
require(result["readback"]==rb["native"],"native result/readback equality")
neg=["missing_core_seed","extra_emission_seed","wrong_shape_hash","wrong_freshness_label","wrong_issue_binding","wrong_generation_source_binding","callback_replaced_shape","targets_before_roots"]
require([x["case"] for x in rb["negative_controls"]]==neg,"negative control coverage")
for row in rb["negative_controls"]:
    require(row["exception"]=="ValueError" and bool(row["message"]),"retained negative rejection")
    require(row["new_neural_forwards"]==row["new_OS_issues"]==0 and row["alpha_reserved"] is False,"negative control side effects")
source_neg=["original_list_rejected_as_map","original_map_rejected_as_list","changed_math_source_binding"]
require([x["case"] for x in rb["source_negative_controls"]]==source_neg,"source negative coverage")
require(rb["source_negative_controls"]==admission["source_negative_controls"],"admission source rejection binding")
require(all(x["exception"]=="ValueError" for x in rb["source_negative_controls"]),"source negative rejection")
rows=[json.loads(line) for line in (OUT/"OPERATIONS.jsonl").read_text().splitlines()]
counts=Counter((row["operation"],row["event"]) for row in rows)
require(set(key[0] for key in counts)=={key for key,value in result["actual_operations"].items() if value},"operation population")
for operation,value in result["actual_operations"].items():
    require(counts[(operation,"attempt")]==counts[(operation,"returned")]==value,"operation event accounting")
block_rows=rows[-rb["original_target_order"]["original_operation_rows"]:]
target_attempt=[i for i,x in enumerate(block_rows) if x["operation"]=="target_readback" and x["event"]=="attempt"]
require(target_attempt==[116]==[rb["original_target_order"]["original_target_attempt_row"]],"target ordering")
generation_before=Counter((x["operation"],tuple(x["address"][1:3])) for x in block_rows[:116] if x["event"]=="returned" and x["operation"] in ("shared","delivery"))
for arm in ("candidate","incumbent"):
    for i in range(4):
        require(generation_before[("delivery",(arm,i))]==1 and generation_before[("shared",(arm,i))]==3,"full original roots before target")
require(not any(x["operation"] in ("shared","delivery") for x in block_rows[116:]),"generation after target")
parity=read(OUT/"seed-map-parity/RESULTS.json")
require(parity["status"]=="complete_actual_seed_map_fork_parity" and [x["mask"] for x in parity["controls"]]==[1,8,15],"three-mask path parity")
require([x["compared_complete_packets"] for x in parity["controls"]]==[19,19,19],"complete parity packet count")
require(parity["all_controls_excluded_from_gate_capital"] is True and parity["sampled_primary_gate_blocks"]==0,"parity excluded from gate")
arithmetic=read(OUT/"actual-eight-root-block/QUALIFICATION_ARITHMETIC.json")
ra=arithmetic["arithmetic"]["risk_arithmetic"]
require(arithmetic["not_a_statistical_acceptance_observation"] is True and ra["QQ_was_retained"] is True and ra["kernel_interval_calls"]==38,"full QQ qualification")
for edge in ("lower","upper"):
    require(Fraction(ra["proper_risk"][edge])==Fraction(ra["proper_student_term"][edge])+Fraction(ra["target_target"][edge]),"independent exact student+QQ arithmetic")
require(arithmetic["risk"]==ra["proper_risk"] and arithmetic["difference"]==arithmetic["arithmetic"]["difference"],"arithmetic/result consistency")
np_files=np_arrays=pt_files=0
pt_bytes=0
packet_schema={
    'ENCODED_STATE.pt':'b861dcce12bd2b8cc8e6b3c76819ae268c0cbaacf387bb9babd6f6bb194efa18',
    'BEFORE_STATE.pt':'b861dcce12bd2b8cc8e6b3c76819ae268c0cbaacf387bb9babd6f6bb194efa18',
    'CORE.pt':'0b62681f6e7be0d53e63f0ca7e33b50813231ea67b5810013e2f6e1ae4b45640',
    'RAW_DECODER.pt':'6f2bfb0db2a558c68800dbea7f1f71e164f29123b7e37f9d667104b4d684f7ff',
    'RAW_EMISSION.pt':'08423acbad4069ee182228ab8b20f56bf3b392fd493c9e86237d9888903c5c66',
    'STOPPED_STATE.pt':'3135537288042a4e54652b83b57999c0d6fccd44b1c41a906f09d8b7f234cc54'}
packet_counts=Counter()
suffixes=Counter()
for name in files:
    p=OUT/name;suffixes[p.suffix]+=1
    require(p.suffix.lower() not in (".pth",".ckpt",".safetensors"),"private checkpoint export")
    if p.suffix==".pt":
        require(p.name in packet_schema,"unregistered Torch packet name")
        packet=torch.load(p,map_location="cpu",weights_only=True)
        packet_digest=hashlib.sha256(json.dumps(describe(packet),sort_keys=True,separators=(",",":")).encode()).hexdigest()
        require(packet_digest==packet_schema[p.name],"retained packet schema differs from reviewed numeric-only profile")
        pt_files+=1;pt_bytes+=p.stat().st_size;packet_counts[p.name]+=1
    if p.suffix==".npz":
        with np.load(p,allow_pickle=False) as z:
            require(len(z.files)==len(set(z.files)),"duplicate array keys")
            for key in z.files:
                require(not z[key].dtype.hasobject,"object array")
                np_arrays+=1
        np_files+=1
    elif p.suffix==".npy":
        value=np.load(p,allow_pickle=False);require(not value.dtype.hasobject,"object array");np_files+=1;np_arrays+=1
require(pt_files==194 and pt_bytes==22190248,"complete numeric Torch packet coverage")
require(dict(packet_counts)=={"ENCODED_STATE.pt":14,"BEFORE_STATE.pt":60,"CORE.pt":60,"RAW_DECODER.pt":20,"RAW_EMISSION.pt":20,"STOPPED_STATE.pt":20},"numeric packet population")
report={"schema":"hepta.noncapital-eight-root.independent-retained-readback.v2","passed":True,"original_result_sha256":EXPECTED_RESULT,"original_all_files_sha256":EXPECTED_ALL,"original_source_manifest_sha256":EXPECTED_SOURCE,"checked_original_output_files":777,"checked_original_output_bytes":22961602,"complete_output_including_inventory_bytes":23112265,"source_members":42,"source_bytes_unchanged":True,"retained_negative_controls_verified":8,"retained_source_negative_controls_verified":3,"negative_controls_reexecuted":False,"original_operation_rows":len(rows),"all_eight_root_deliveries_before_target_independently_recounted":True,"exact_rational_student_plus_QQ_recomputed":True,"numpy_files_read_without_pickle":np_files,"numpy_arrays_read_without_pickle":np_arrays,"extension_counts":dict(suffixes),"private_checkpoint_export":False,"pt_numeric_packet_files_read_weights_only":pt_files,"pt_numeric_packet_bytes":pt_bytes,"numeric_packet_schema_whitelist":packet_schema,"numeric_packet_counts":dict(packet_counts),"initial_reader_extension_only_rejection_preserved":True,"new_neural_forwards":0,"new_OS_issues":0,"alpha_reserved":False,"primary_gate_inputs":0,"optimizer_updates":0,"reading_environment":{"python":sys.version.split()[0],"numpy":np.__version__,"torch":torch.__version__},"observed_unix":time.time()}
destination=ROOT/"INDEPENDENT_READBACK_V2.json"
write(destination,report)
print(json.dumps(report,sort_keys=True))
