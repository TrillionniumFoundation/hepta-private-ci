"""Independent receipt, retained-menu and exact export checks. No producer import or model/solver execution."""
import hashlib
import json
import math
import stat
import struct
from fractions import Fraction as F
from pathlib import Path

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/continuous_policy_shared90_endpoint_repair_v1")
COUNT = 0

def need(value, label):
    global COUNT
    COUNT += 1
    if not value:
        raise AssertionError(label)

def read(path, expected=None):
    path = Path(path)
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "regular single-link original")
    raw = path.read_bytes()
    b = path.stat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) == (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns), "stable complete read")
    pin = {"path":str(path),"name":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
           "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
    if expected:
        for key in ("bytes","sha256","git_blob"):
            if key in expected:
                need(pin[key] == expected[key], "full pin "+key)
    return raw,pin

def rat(value):
    need(isinstance(value,list) and len(value)==2, "exact fraction pair")
    return F(int(value[0]),int(value[1]))

def decode(word):
    return F.from_float(struct.unpack("<f",word.to_bytes(4,"little"))[0])

def project(words):
    out=[]
    for a in range(5):
        row=words[22*a:22*(a+1)]
        s=sum(row[18:22])+words[110+a]
        out.extend(row[:16]+[s+row[16],s+(row[16]+row[17])/2])
    return out

def domain(theta):
    need(len(theta)==90, "90 coordinates")
    for a in range(5):
        row=theta[18*a:18*(a+1)]
        x,y=row[16:]
        need(all(abs(v)<=4 for v in row[:16]) and abs(x)<=24 and abs(2*y-x)<=24 and abs(x-y)<=4,"original box/hexagon")

def feasible(record):
    scores=record["numeric_scores"]
    raw=scores["all32_original_margins"];guard=scores["all24_guard_margins"]
    need(len(raw)==len(guard)==8 and all(len(x)==4 for x in raw) and all(len(x)==3 for x in guard), "complete quality")
    need(all(math.isfinite(v) for row in raw+guard for v in row), "finite margins")
    a=all(v>=0 for row in raw for v in row)
    b=all(v>=0 for row in guard for v in row)
    need(scores["numeric_all32_pass"] is a and scores["numeric_all24_guard_pass"] is b,"quality flags from original numeric rows")
    return a and b

obs=json.loads((ROOT/"ROOT_EXECUTION_OBSERVATIONS.json").read_bytes())
need(obs["launch"]["session_id"]==46215 and obs["launch"]["chunk_id"]=="aac26f","original operation")
need(obs["terminal"]["exit_code"]==0 and obs["terminal"]["chunk_id"]=="142ecd","normal terminal")
wire=json.loads(obs["terminal"]["output"])
need(wire["publication_complete"] is True and wire["exit_code"]==0 and wire["files"]==11 and wire["bytes"]==2051100,"original complete output receipt")
spec=json.loads((ROOT/"INPUT.json").read_bytes())
proc=json.loads((ROOT/"PROCESS.json").read_bytes())
read(proc["source"]["path"],proc["source"]);read(proc["input"]["path"],proc["input"])
for pin in spec["files"].values():read(pin["path"],pin)
directory=Path(spec["output"])
manifest_raw,manifest_pin=read(directory/"MANIFEST.json")
manifest=json.loads(manifest_raw)
need(manifest["manifest_excludes_itself"] is True and len(manifest["files"])==10,"manifest")
rows=manifest["files"]
need(len({x["name"] for x in rows})==10 and {p.name for p in directory.iterdir()}=={x["name"] for x in rows}|{"MANIFEST.json"},"exact 11-file namespace")
raws={};pins=[]
for row in rows:
    body,pin=read(directory/row["name"],row);raws[row["name"]]=body;pins.append(pin)
pins.append(manifest_pin)
need(sum(x["bytes"] for x in pins)==2051100,"complete byte total")
j={name:json.loads(body) for name,body in raws.items() if name.endswith(".json")}
result=j["RESULT.json"];receipt=j["RECEIPT.json"];trace=j["TRACE.json"]
need(result["exit_code"]==receipt["exit_code"]==0 and result["status"]==wire["status"],"normal logical terminal")
need(receipt["inputs_before_after_verified"] is True and result["accepted_as_new_strict_lower"] is False,"status scope")
need(receipt["CPU_seconds"]<28 and receipt["wall_seconds"]<43,"original total resource budget")
for key,value in {"SLSQP_entered":6,"SLSQP_returned":6,"exported_heads":42,"RNE32_calls":4830,"cohorts":168,"head_forward_calls":80,"head_node_evaluations":5760,"repair_rounds":6,"repair_trial_slots":42,"origin_head_checks":2}.items():
    need(result["counts"][key]==receipt["counts"][key]==wire["primary"]["counts"][key]==value,"fixed menu count "+key)
need(len(trace["campaigns"])==2 and len(trace["QP_records"])==6,"two complete repair campaigns")
for i,phase in enumerate(trace["campaigns"]):
    need(phase["profile"]==("mean","implicit_cubic_q8over9")[i] and phase["complete"] is True and len(phase["rounds"])==3,"fixed balanced campaign")
    need(phase["CPU_cap"]==8 and phase["wall_cap"]==12 and phase["CPU_seconds"]<=8 and phase["wall_seconds"]<=12,"equal resource caps")
for item in trace["QP_records"]:
    need(item["entered"] is True and item["returned"] is True and len(item["all7_trials"])==7,"all seven trials, no early exit")
    need(item["zero_initial90_binary64_le_hex"]==bytes(720).hex(),"same QP initial")
    need(item["all7_evaluated_without_early_break"] is True and item["after_deficit"]<=item["before_deficit"],"recorded carry rule")
menu=j["CANDIDATES.json"]["result"]
old=json.loads(Path(spec["files"]["prior_candidates"]["path"]).read_bytes())["result"]["all27_exported_heads"]
need(len(menu["all27_inherited_heads"])==27 and len(menu["all42_new_heads"])==42 and j["CANDIDATES.json"]["partial_records"]==[],"69 candidates retained")
for before,after in zip(old,menu["all27_inherited_heads"]):
    need(after==dict(before,origin="v2",inherited_saved_numeric_scores=True),"complete original candidate unchanged")
new=menu["all42_new_heads"]
lifts=j["LIFT_CHECK.json"]["records"];nodes=j["NODE_LAWS.json"]["records"];heads=raws["HEADS.f32le"]
need(len(heads)==19320 and len(lifts)==len(nodes)==42,"42 final heads/lifts/nodes")
original_heads=Path(spec["files"]["prior_heads"]["path"]).read_bytes()
origin_theta={name:project([decode(int.from_bytes(original_heads[i*460+4*k:i*460+4*k+4],"little")) for k in range(115)]) for name,i in (("mean",1),("implicit_cubic_q8over9",14))}
for i,(candidate,lift,node) in enumerate(zip(new,lifts,nodes)):
    body=heads[460*i:460*(i+1)];sha=hashlib.sha256(body).hexdigest()
    need(candidate["head_index"]==lift["head_index"]==node["head_index"]==i,"new index")
    need(candidate["policy_f32le_sha256"]==lift["policy_f32le_sha256"]==node["policy_f32le_sha256"]==sha,"all actual export bytes")
    need(candidate["training_profile"]==("mean" if i<21 else "implicit_cubic_q8over9") and candidate["repair_round"]==(i%21)//7 and candidate["repair_trial"]==i%7,"full balanced ordered trial menu")
    theta=[rat(v) for v in lift["theta90_exact_before_lift"]];pre=[rat(v) for v in lift["exact115_before_RNE"]]
    domain(theta);weight=[];bias=[]
    for a in range(5):
        row=theta[18*a:18*(a+1)];x,y=row[16:];lo=max(F(-20),x-4,2*y-x-4);hi=min(F(20),x+4,2*y-x+4);s=(lo+hi)/2
        need(lo<=hi,"nonempty exact lift")
        weight.extend(row[:16]+[x-s,2*y-x-s]+[s/5]*4);bias.append(s/5)
        action=lift["action_lift"][a]
        need(action["action"]==a and [rat(v) for v in action["S_interval"]]==[lo,hi] and rat(action["S"])==s and rat(action["u"])==x-s and rat(action["v"])==2*y-x-s and rat(action["bias_and_four_masks"])==s/5,"independent exact action lift")
    need(weight+bias==pre and len(pre)==115,"all115 exact pre-RNE values")
    decoded=[]
    for k,target in enumerate(pre):
        word=int.from_bytes(body[4*k:4*k+4],"little");actual=decode(word);decoded.append(actual)
        need(abs(actual)<=4,"final box4")
        adjacent=[1,0x80000001] if word in (0,0x80000000) else [word-1,word+1]
        for neighbor in adjacent:
            other=decode(neighbor)
            need(abs(actual-target)<=abs(other-target),"independent nearest F32")
            if abs(actual-target)==abs(other-target):
                need(word%2==0,"ties-even")
        if target==0:need(word==0,"canonical exact positive zero")
    projected=project(decoded);domain(projected)
    need(projected==[rat(v) for v in lift["theta90_exact_from_final_F32"]],"independent projection")
    distance=max(abs(a-b) for a,b in zip(projected,origin_theta[candidate["training_profile"]]))
    need(distance==rat(candidate["post_F32_distance_from_full_endpoint_inf"]) and distance<=F(1,4),"actual post-F32 origin radius")
    need(node["actual_Torch_or_original_model_forward"] is False and len(node["contexts"])==8,"numeric scope and all contexts")
    feasible(candidate)
families={}
for name,indices in (("mean",range(1,14)),("implicit_cubic_q8over9",range(14,27))):
    family=[menu["all27_inherited_heads"][k] for k in [0]+list(indices)]+[r for r in new if r["training_profile"]==name]
    need(len(family)==35,"full family35")
    families[name]=[r for r in family if feasible(r)]
selected={"A":max(families["mean"],key=lambda r:r["numeric_scores"]["profiles"]["mean"]["global_mean"]),
          "B":max(families["mean"],key=lambda r:r["numeric_scores"]["profiles"]["implicit_cubic_q8over9"]["global_mean"]),
          "C":max(families["implicit_cubic_q8over9"],key=lambda r:r["numeric_scores"]["profiles"]["implicit_cubic_q8over9"]["global_mean"])}
follow=j["STRICT_FOLLOWUP.json"]
for role,candidate in selected.items():
    need(menu["roles"][role]==candidate,"independent role selection "+role)
    r=result["numerically_selected_roles"][role];h=follow["three_roles_no_deduplication"][role]
    need(r["origin"]==candidate["origin"] and r["head_index"]==candidate["head_index"] and r["numeric_scores"]==candidate["numeric_scores"],"result role")
    family_heads=original_heads if candidate["origin"]=="v2" else heads
    body=family_heads[460*candidate["head_index"]:460*(candidate["head_index"]+1)]
    whole=h["whole_HEADS"];read(whole["path"],whole)
    need(h["final115_f32le_hex"]==body.hex() and h["offset"]==460*candidate["head_index"] and h["policy_sha256"]==hashlib.sha256(body).hexdigest(),"strict handoff original/new source identity")
old_bounds=json.loads(Path(spec["files"]["strict_result"]["path"]).read_bytes())["profile_bounds"]
need(result["current_accepted_bounds_unchanged"]==follow["existing_profile_bounds_preserved"]==old_bounds,"old strict bounds exactly retained")
normal={"schema":"hepta.root.shared90-endpoint-repair-v1.normal","complete":True,"original_session":46215,"original_launch_chunk":"aac26f","normal_terminal_chunk":"142ecd","normal_exit_code":0,
        "source":proc["source"],"input":proc["input"],"files":pins,"total_bytes":2051100,"independent_checks":COUNT,
        "all_source_and_input_postimages_equal":True,"all69_candidates_retained":True,"all42_lifts_and_RNE_independently_checked":True,
        "all_three_roles_selected_from_full_correct_families":True,"numeric_roles":result["numerically_selected_roles"],"numeric_primary_C_minus_A":result["numeric_primary_C_minus_A"],"numeric_primary_C_minus_B":result["numeric_primary_C_minus_B"],
        "CPU_seconds":receipt["CPU_seconds"],"wall_seconds":receipt["wall_seconds"],"maxrss_bytes_linux":receipt["maxrss_bytes_linux"],
        "new_strict_lower_accepted":False,"existing_profile_bounds_preserved":old_bounds,"actual_Torch_law_checked":False,
        "receiver_scope":"stdlib full byte/pin/manifest/menu/float-word exact lift+RNE validation; no producer import, solver, new policy forward or recursive utility evaluation"}
body=(json.dumps(normal,ensure_ascii=False,indent=2)+"\n").encode()
with (ROOT/"ROOT_NORMAL.json").open("xb") as f:f.write(body)
need((ROOT/"ROOT_NORMAL.json").read_bytes()==body,"normal full readback")
print(json.dumps({"normal":True,"checks":COUNT,"files":len(pins),"bytes":sum(x["bytes"] for x in pins),"root_normal_bytes":len(body),"root_normal_sha256":hashlib.sha256(body).hexdigest(),"root_normal_git_blob":hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest(),"new_strict_lower_accepted":False}))

