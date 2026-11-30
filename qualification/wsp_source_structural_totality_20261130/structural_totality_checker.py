"""Pinned-source structural qualification. No sampled world, graph, NN or RNG call.
The accompanying induction is the proof; finite controls audit the stated guard
abstraction and refusal boundaries in the original, unmodified source functions.
"""
import ast
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import numpy as np

EXPECTED = {
 "joint_task":"51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5",
 "legacy_task":"d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06",
 "joint_deploy":"c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26",
 "planning":"2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687",
 "run_head_edit":"fe0681ef732b660db0b195bda21cf9ab40b0d6cd8b7fe0c69ade7b9e67198b6f",
 "checked_replay":"d0922ab0c458d9d382e1f9c851c52731c4a71256870000862dbebf5d38366b24",
 "value_graph":"a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118",
 "own_context":"0832db7699646a8ff7cf5daff4696972884a82f0ec89c2b29f8d5f435ca5d64a",
 "public_sampling":"ba9a39e0581bbbbae41c4bf4b30b4acd14553c932752afb385851905b4fc2de7",
 "paired_world":"79e06d5f109364f81dbd0a1de4d574aadf14e3e71717616efbce248c02f8752e"
}
START=time.monotonic()
CPU=time.process_time()
ROOT=Path(__file__).resolve().parent
bindings=json.loads((ROOT/"INPUT_BINDINGS.json").read_bytes())
sources={}
pins={}
trees={}
manifest_pin=bindings["original_manifest"]
manifest_raw=Path(manifest_pin["path"]).read_bytes()
if (len(manifest_raw)!=manifest_pin["bytes"]
        or hashlib.sha256(manifest_raw).hexdigest()!="3e6b151f79d9517566a9ac6b6095804c8cabbf4ff8e08cc1d7840937bb8d29f6"):
    raise ValueError("original causal source manifest")
original_manifest=json.loads(manifest_raw)
original_members={Path(p["path"]).stem:p for p in original_manifest["original_files"]}
numeric_pin=bindings["numerical_certificate"]
if (bindings["numeric_receipt_mode"]!="EXPECTED_EXTERNAL_PIN_ONLY"
        or numeric_pin!={"bytes":39472,"sha256":"8479f0f1ef853797422808230901f83c55ceb278873924a7cc680c9c8b5b1584"}):
    raise ValueError("explicit expected-only numeric certificate identity")
# No numerical receipt, checkpoint, physical graph or data is read by this CI.
numeric_locally_verified=False

for role,expected in EXPECTED.items():
    pin=bindings["sources"][role]
    path=Path(pin["path"])
    raw=path.read_bytes()
    if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=expected or pin["sha256"]!=expected:
        raise ValueError("pinned original source identity: "+role)
    member=original_members[role]
    if (member["sha256"]!=expected or member["bytes"]!=len(raw)
            or Path(manifest_pin["path"]).parent/member["path"]!=path):
        raise ValueError("original source-manifest mapping: "+role)
    sources[role]=raw.decode()
    trees[role]=ast.parse(sources[role],filename=role+".py")
    pins[role]=dict(pin)
def canonical(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def require(condition,label):
    if not condition:
        raise AssertionError(label)
def nodes(role,name):
    return [n for n in trees[role].body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name]
def node(role,name):
    found=nodes(role,name)
    require(len(found)==1,"exactly one source definition "+role+"/"+name)
    return found[0]
def literal_assignment(role,name):
    for n in trees[role].body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError("literal assignment "+role+"/"+name)

# Bootstrap only the frozen original selected() definition; do not import any
# original experiment entrypoint. Then use this original selector unchanged.
selector_namespace={"ast":ast,"Path":Path}
exec(compile(ast.Module(body=[copy.deepcopy(node("own_context","selected"))],type_ignores=[]),
             "<original selected definition>","exec"),selector_namespace)
selected=selector_namespace["selected"]
common={"np":np,"Path":Path,"copy":copy}
legacy=selected(pins["legacy_task"]["path"],{"public_features"},{"ACTIONS","PUBLIC_NAMES"},dict(common))
task=selected(pins["joint_task"]["path"],
              {"validate_public","initial","legal","due_request","successor","public_features","history_features"},
              {"SCHEMA","ACTIONS"},dict(common,legacy_public_features=legacy["public_features"]))
paired=selected(pins["paired_world"]["path"],{"numeric","public_contract"},{"DOMAINS"},{"math":math})
DOMAINS=paired["DOMAINS"]
expected_domains={
 "IID":dict(duration=(.25,.5),drive=(-1,0,1),reliability=(.65,.85),read_price=(.03,.12),
            read_delay=(1,2),latency_price=.025,repair_price=.03,failure_probability=.08),
 "OOD":dict(duration=(.25,.75,1.5),drive=(-1,0,1),reliability=(.55,.95),read_price=(.01,.18),
            read_delay=(1,2),latency_price=.04,repair_price=.05,failure_probability=.16)}
require(DOMAINS==expected_domains,"complete frozen paired support")
require(literal_assignment("value_graph","TERMINAL")==(0,4,5),"terminal actions")
require(literal_assignment("joint_task","ACTIONS")==("STOP","WAIT","READ","REPAIR","SUBMIT_0","SUBMIT_1"),
        "action names and order")

# Guard dependencies are independently recorded from the actual AST. This finite
# control signature is why whole schedules and physical probabilities need not
# be enumerated to bound graph branching.
def literal_fields(n,base):
    found=set()
    for x in ast.walk(n):
        if isinstance(x,ast.Subscript) and isinstance(x.value,ast.Name) and x.value.id==base:
            if not isinstance(x.slice,ast.Constant) or type(x.slice.value) is not str:
                raise AssertionError("unexpected dynamic field access in guard")
            found.add(x.slice.value)
    return found
guard_fields={
 "legal_state":sorted(literal_fields(node("joint_task","legal"),"state")),
 "legal_public":sorted(literal_fields(node("joint_task","legal"),"public")),
 "due_state":sorted(literal_fields(node("joint_task","due_request"),"state")),
 "due_public":sorted(literal_fields(node("joint_task","due_request"),"public"))}
require(set(guard_fields["legal_state"])=={"terminal","tick","budget","broken","pending"},"legal guard abstraction")
require(set(guard_fields["legal_public"])=={"read_delay"},"legal public abstraction")
require(set(guard_fields["due_state"])=={"tick","pending"},"due guard abstraction")
require(set(guard_fields["due_public"])=={"read_delay"},"due public abstraction")

sampler=node("public_sampling","public_world")
choice_calls=[x for x in ast.walk(sampler) if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute)
              and isinstance(x.func.value,ast.Name) and x.func.value.id=="rng" and x.func.attr=="choice"]
require(len(choice_calls)==6,"six deterministic source draw sites: five schedules and prior")
six_draws=[]
for call in choice_calls:
    if len(call.args)==2:
        require(isinstance(call.args[1],ast.Constant) and call.args[1].value==6,"six public slots")
        six_draws.append(ast.unparse(call.args[0]))
    else:
        require(len(call.args)==1 and isinstance(call.args[0],ast.Name) and call.args[0].id=="prior_distances",
                "prior support draw")
require(set(six_draws)=={"domain['durations']","domain['drives']","domain['reliabilities']",
                         "domain['prices']","domain['delays']"},"public support source sites")
# No sampler, RNG, seed_for or graph builder is executed in this qualification.

# Direct id reads in the active dataflow. Generic delegation is covered by the
# source-level call/dataflow argument in the proof, not by a token scan alone.
active_nodes={
 "joint_task":["validate_public","initial","legal","due_request","successor","public_features","Oracle"],
 "legacy_task":["public_features"],
 "joint_deploy":["prior_mass","NumpyPolicy"],
 "planning":["OwnTableLaw"],
 "run_head_edit":["outcomes"],
 "value_graph":["build","semantic_inputs","strict_hidden","strict_scores","evaluate"]}
id_accesses=[]
for role,names in active_nodes.items():
    for name in names:
        for x in ast.walk(node(role,name)):
            if (isinstance(x,ast.Subscript) and isinstance(x.slice,ast.Constant) and x.slice.value=="id"):
                id_accesses.append({"role":role,"definition":name,"line":x.lineno,
                                    "expression":ast.unparse(x)})
            if (isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=="get"
                    and x.args and isinstance(x.args[0],ast.Constant) and x.args[0].value=="id"):
                id_accesses.append({"role":role,"definition":name,"line":x.lineno,"expression":ast.unparse(x)})
require(id_accesses and all(x["role"]=="joint_task" and x["definition"]=="validate_public" for x in id_accesses),
        "only active direct id reads are validation")
task_names=None
for x in ast.walk(node("own_context","load")):
    if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="task_names" for t in x.targets):
        task_names=ast.literal_eval(x.value)
require(task_names is not None and "Owner" not in task_names,"packet Owner excluded by original AST selection")
build_ast=ast.unparse(node("value_graph","build"))
require("WorldPolicy" not in build_ast and "ctx.OwnTableLaw" in build_ast and "ctx.outcomes" in build_ast,
        "actual graph dependency closure")

def public_fixture(domain,delay,phase=0,identifier="structural-control"):
    d=DOMAINS[domain]
    return dict(schema=task["SCHEMA"],id=identifier,deadline=6,initial_budget=3,target_tick=6,
                duration=[max(d["duration"])]*6,drive=[-1,0,1,-1,0,1],
                reliability=[d["reliability"][(i+phase)%2] for i in range(6)],
                read_price=[max(d["read_price"])]*6,read_delay=[delay]*6,prior_distance=.125,
                latency_price=d["latency_price"],repair_price=d["repair_price"],
                failure_probability=d["failure_probability"],
                packets=["not_opened_"+str(i)+".json" for i in range(6)],packet_sha256=["0"*64]*6)

def require_control_invariant(s):
    require(type(s["tick"]) is int and 0<=s["tick"]<=6,"tick range")
    require(type(s["budget"]) is int and 0<=s["budget"]<=3,"budget range")
    require(not s["terminal"],"only nonterminal graph nodes")
    require(not (s["broken"] and s["pending"] is not None),"broken/pending mutually exclusive")
    p=s["pending"]
    if p is not None:
        require(1<=s["tick"]<=5 and p=={"source_tick":s["tick"]-1,"due_tick":s["tick"]+1},
                "reachable pending is delayed-two read due next boundary")
        require(s["budget"]<=2,"pending consumes one read")
    if s["broken"]:
        require(s["budget"]<=2,"broken requires a prior failed read")
    history=s["history"]
    times=[h["observation_tick"] for h in history]
    require(times==sorted(set(times)) and all(1<=t<=s["tick"] for t in times),"causal unique history")
    require(len(history)<=3-s["budget"]-(p is not None)-(s["broken"] is True),"read accounting overapproximation")
    require(all(h["observation_tick"]-h["source_tick"] in (1,2) and h["observation"] in (0,1)
                for h in history),"source and completion history")

def completions(public,state,action):
    due=task["due_request"](public,state,action)
    return [None] if due is None else [dict(failure=True,observation_tick=due),
           dict(observation=0,observation_tick=due),dict(observation=1,observation_tick=due)]

cases=[]
maximum_by_mode={"healthy":0,"broken":0,"pending":0}
transitions=0
terminal_transitions=0
feature_rows=0
for domain in ("IID","OOD"):
    for delay in (1,2):
        for phase in (0,1):
            public=public_fixture(domain,delay,phase)
            alternate=copy.deepcopy(public);alternate["id"]="renamed-structural-control"
            paired["public_contract"](public,domain)
            task["validate_public"](public)
            require(task["initial"](public)==task["initial"](alternate),"initial id invariance")
            for tick in range(7):
                for budget in range(4):
                    for mode in ("healthy","broken","pending"):
                        if mode=="broken" and (tick==0 or budget==3):continue
                        if mode=="pending" and (not 1<=tick<=5 or budget==3):continue
                        max_history=min(tick-(mode=="pending"),3-budget-(mode!="healthy"))
                        if max_history<0:continue
                        for nh in sorted({0,max_history}):
                            state=task["initial"](public)
                            last_tick=tick-(mode=="pending")
                            times=list(range(last_tick-nh+1,last_tick+1))
                            history=[dict(source_tick=t-1,observation_tick=t,observation=t%2,
                                          reliability=public["reliability"][t-1]) for t in times]
                            state.update(tick=tick,budget=budget,broken=mode=="broken",
                                         pending={"source_tick":tick-1,"due_tick":tick+1} if mode=="pending" else None,
                                         history=history,elapsed=sum(public["duration"][:tick]),charges=.75 if tick else 0.)
                            if history:
                                state.update(last_symbol=2*history[-1]["observation"]-1,
                                             last_reliability=history[-1]["reliability"])
                            require_control_invariant(state)
                            features=task["public_features"](public,state)
                            other=task["public_features"](alternate,state)
                            feature_rows+=2
                            require(features.shape==(43,) and features.dtype==np.float64 and np.isfinite(features).all(),
                                    "finite 43 public features")
                            require(np.array_equal(features,other),"public feature id invariance")
                            require(float(np.max(np.abs(features)))<2,"public feature bound")
                            history_features=task["history_features"](state)
                            require(history_features.shape==(12,) and np.isfinite(history_features).all(),"finite history encoding")
                            mask=task["legal"](public,state)
                            require(mask==task["legal"](alternate,state),"legal id invariance")
                            require(all(mask[a] for a in (0,4,5)),"three terminal actions always legal")
                            children=0
                            before=copy.deepcopy(state)
                            for action,good in enumerate(mask):
                                if not good:continue
                                branches=completions(public,state,action)
                                if action not in (0,4,5):children+=len(branches)
                                for completion in branches:
                                    after=task["successor"](public,state,action,completion)
                                    alternative=task["successor"](alternate,state,action,completion)
                                    require(after==alternative and state==before,"successor id invariance and source immutability")
                                    if action in (0,4,5):
                                        terminal_transitions+=1
                                        require(after["terminal"] and after["pending"] is None and after["tick"]==tick,
                                                "terminal transitions do not advance")
                                        require(not any(task["legal"](public,after)),"terminal rejects later action")
                                        continue
                                    transitions+=1
                                    require_control_invariant(after)
                                    require(after["tick"]==tick+1 and after["budget"]==budget-(action==2),
                                            "continuation increments tick once and consumes only reads")
                                    require(math.isfinite(after["charges"]) and after["charges"]>=state["charges"]
                                            and math.isfinite(after["elapsed"]),"finite monotone representative bookkeeping")
                                    due=task["due_request"](public,state,action)
                                    success=due is not None and not completion.get("failure",False)
                                    require(len(after["history"])==nh+success,"exact history append count")
                                    if success:
                                        item=after["history"][-1]
                                        require(item["observation_tick"]==tick+1
                                                and item["reliability"]==public["reliability"][tick],
                                                "current-at-due slot, not source-time slot")
                                    if after["history"]:
                                        require(after["last_symbol"]==2*after["history"][-1]["observation"]-1
                                                and after["last_reliability"]==after["history"][-1]["reliability"],
                                                "last observation consistency")
                            maximum_by_mode[mode]=max(maximum_by_mode[mode],children)
                            require(children<=4 and (tick<6 or children==0),"uniform continuation-tree branching")
                            cases.append(dict(domain=domain,delay=delay,phase=phase,tick=tick,budget=budget,
                                              mode=mode,history_length=nh,legal=mask,children=children))
require(maximum_by_mode=={"healthy":4,"broken":2,"pending":3},"attained mode-specific branch bounds")
require(sum(4**t for t in range(7))==5461 and 5461<20000,"complete tree below unchanged graph cap")


# A sharper source bound keeps the read budget and reachable modes. The max
# recurrence allows delay choices independently at each control state and
# therefore dominates every globally fixed six-slot delay schedule.
tree_memo={}
def budget_tree(k,b,mode):
    key=(k,b,mode)
    if key in tree_memo:return tree_memo[key]
    n=1
    if k:
        if mode=="broken":
            n+=budget_tree(k-1,b,"broken")+budget_tree(k-1,b,"healthy")
        elif mode=="pending":
            n+=budget_tree(k-1,b,"broken")+2*budget_tree(k-1,b,"healthy")
        else:
            n+=budget_tree(k-1,b,"healthy")
            if b:
                one=budget_tree(k-1,b-1,"broken")+2*budget_tree(k-1,b-1,"healthy")
                two=budget_tree(k-1,b-1,"pending") if k>=2 else 0
                n+=max(one,two)
    tree_memo[key]=n
    return n
require([budget_tree(k,3,"healthy") for k in range(7)]==[1,5,19,67,207,555,1317],
        "independently precomputed integer read-budget bound")
delay_controls=[]
for code in range(64):
    delays=[1+((code>>i)&1) for i in range(6)]
    memo={}
    def fixed_tree(t,b,mode):
        key=(t,b,mode)
        if key in memo:return memo[key]
        n=1
        if t<6:
            if mode=="broken":n+=fixed_tree(t+1,b,"broken")+fixed_tree(t+1,b,"healthy")
            elif mode=="pending":n+=fixed_tree(t+1,b,"broken")+2*fixed_tree(t+1,b,"healthy")
            else:
                n+=fixed_tree(t+1,b,"healthy")
                if b and t+delays[t]<=6:
                    if delays[t]==1:n+=fixed_tree(t+1,b-1,"broken")+2*fixed_tree(t+1,b-1,"healthy")
                    else:n+=fixed_tree(t+1,b-1,"pending")
        memo[key]=n
        return n
    delay_controls.append({"delays":delays,"unmerged_tree_nodes":fixed_tree(0,3,"healthy")})
require(max(r["unmerged_tree_nodes"] for r in delay_controls)==1317
        and min(r["unmerged_tree_nodes"] for r in delay_controls)==195
        and [r["delays"] for r in delay_controls if r["unmerged_tree_nodes"]==1317]==[[1]*6],
        "all 64 abstract delay control words match the sharper bound")

# Explicit current-at-due delayed read and failure/reset witnesses.
p=public_fixture("OOD",2,0)
s0=task["initial"](p)
s1=task["successor"](p,s0,2,None)
s2=task["successor"](p,s1,1,dict(observation=1,observation_tick=2))
require(s1["pending"]=={"source_tick":0,"due_tick":2}
        and s2["history"][-1]["reliability"]==p["reliability"][1]
        and p["reliability"][0]!=p["reliability"][1],"delayed read uses actual completion reliability")
failed=task["successor"](p,s1,1,dict(failure=True,observation_tick=2))
waited=task["successor"](p,failed,1,None)
repaired=task["successor"](p,failed,3,None)
require(failed["pending"] is None and failed["broken"] and waited["broken"] and not repaired["broken"],
        "failure clears pending, wait retains broken, repair clears broken")
require(failed["budget"]==repaired["budget"]==2 and not failed["history"],"reset does not grant a free read")

refusals=[]
def refused(name,fn,exception=(ValueError,AssertionError)):
    try:fn()
    except exception as error:
        refusals.append({"name":name,"exception":type(error).__name__,"message":str(error)})
    else:raise AssertionError("expected refusal: "+name)
refused("read_while_broken",lambda:task["due_request"](p,failed,2))
refused("read_while_pending",lambda:task["due_request"](p,s1,2))
deadline=copy.deepcopy(s0);deadline["tick"]=6
refused("wait_at_deadline",lambda:task["due_request"](p,deadline,1))
refused("completion_without_due",lambda:task["successor"](p,s0,1,dict(observation=0,observation_tick=1)))
refused("missing_due_completion",lambda:task["successor"](p,s1,1,None))
refused("wrong_completion_tick",lambda:task["successor"](p,s1,1,dict(observation=0,observation_tick=1)))
refused("failure_and_observation",lambda:task["successor"](p,s1,1,dict(failure=True,observation=0,observation_tick=2)))
refused("nonbinary_observation",lambda:task["successor"](p,s1,1,dict(observation=2,observation_tick=2)))
for label,key,value in (("empty_id","id",""),("oversized_id","id","x"*257),
                        ("wrong_target","target_tick",5),("wrong_delay","read_delay",[3]*6),
                        ("wrong_prior","prior_distance",.5)):
    bad=copy.deepcopy(p);bad[key]=value
    refused(label,lambda bad=bad:task["validate_public"](bad))

# This deliberately unreachable state demonstrates why the invariant must be
# proved from initial; original legal() is not a general external-state validator.
bad=copy.deepcopy(s1);bad["broken"]=True
bad_children=sum(len(completions(p,bad,a)) for a,g in enumerate(task["legal"](p,bad)) if g and a not in (0,4,5))
require(bad_children==6,"counterexample to unconditional arbitrary-state branching bound")
refused("audit_rejects_broken_and_pending",lambda:require_control_invariant(bad))
for name,changes in (("audit_rejects_tick_7",{"tick":7}),("audit_rejects_negative_budget",{"budget":-1}),
                     ("audit_rejects_pending_due_in_two",{"pending":{"source_tick":0,"due_tick":3}})):
    bad=copy.deepcopy(s1);bad.update(changes)
    refused(name,lambda bad=bad:require_control_invariant(bad))

case_bytes=canonical(cases)
OUT=ROOT/"control_execution_v1"
OUT.mkdir(exist_ok=False)
with (OUT/"ABSTRACT_ONE_STEP_CASES.json").open("xb") as h:
    h.write(case_bytes);h.flush();os.fsync(h.fileno())
result={
 "schema":"hepta-original-source-structural-totality-v1",
 "status":"PASS_SOURCE_PINNED_STRUCTURAL_CONTROLS",
 "proof_kind":"human-reviewed induction plus deterministic source guard qualification; not a theorem-prover claim",
 "source_pins":pins,
 "original_source_manifest_sha256":hashlib.sha256(manifest_raw).hexdigest(),
 "public_support":{k:{a:list(v) if isinstance(v,tuple) else v for a,v in d.items()} for k,d in DOMAINS.items()},
 "original_methods_modified":False,
 "guard_fields":guard_fields,
 "public_sampler_static_choice_sites":six_draws,
 "active_direct_id_reads":id_accesses,
 "original_selected_task_names":sorted(task_names),
 "packet_owner_selected":False,
 "abstract_one_step_control_cases":len(cases),
 "case_array_sha256":hashlib.sha256(case_bytes).hexdigest(),
 "case_array_bytes":len(case_bytes),
 "continuation_successor_controls":transitions,
 "terminal_successor_controls":terminal_transitions,
 "public_feature_control_rows":feature_rows,
 "mode_branch_maxima":maximum_by_mode,
 "maximum_ticks":6,"generic_four_branch_tree_bound":5461,"maximum_full_tree_nodes":1317,"unchanged_graph_cap":20000,
 "budget_tree_H3_by_remaining":[budget_tree(k,3,"healthy") for k in range(7)],
 "delay_only_abstract_control_words":delay_controls,
 "maximum_reads":3,"maximum_failures":3,"maximum_repairs":3,"maximum_completed_observations":3,
 "history_completion_time_semantics":"strictly increasing observation_tick; current-at-due reliability",
 "unreachable_broken_and_pending_counterexample":{"original_continuation_children":bad_children,
    "source_legal_alone_rejects":False,"audit_reachability_precondition_rejects":True,
    "does_not_occur_from_original_initial":True},
 "refusal_controls":refusals,
 "numeric_totality_certificate":bindings["numerical_certificate"],
 "numeric_certificate_bytes_verified_in_this_run":False,
 "combined_status":"STRUCTURE_ONLY_EXPECTED_NUMERIC_PIN_NOT_VERIFIED_HERE",
 "prior_mass_grid_inference_erratum":"Earlier sorted-full-grid assumption was retracted. Actual coordinates place 31 interior entries first, then -1,+1; original prior_mass index is correct. No source bug or model edit follows.",
 "structural_proof_limits":["No model/table numerical property follows from these controls alone.",
    "No full public schedule space, world DAG, neural forward or experiment sample was enumerated.",
    "The active dataflow id-invariance argument includes generic delegation and is not established by the AST id-token check alone.",
    "The latent exact policy requires the separately pinned arithmetic, model-shape, transition and native-unary contracts.",
    "Operational failures cannot be removed from the family or replaced by a new sample."],
 "scientific_worlds":0,"entropy_draws":0,"matrix_products":0,"hidden_forwards":0,
 "readout_forwards":0,"solver_calls":0,"gradient_steps":0,"model_writes":0,
 "cpu_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START}
with (OUT/"RESULT.json").open("xb") as h:
    h.write(canonical(result));h.flush();os.fsync(h.fileno())
public_result={k:v for k,v in result.items() if k not in ("source_pins","numeric_totality_certificate")}
public_result["source_pins"]={k:{"bytes":v["bytes"],"sha256":v["sha256"]} for k,v in pins.items()}
public_result["numeric_totality_certificate"]={k:v for k,v in bindings["numerical_certificate"].items() if k!="path"}
with (OUT/"PUBLIC_RESULT.json").open("xb") as h:
    h.write(canonical(public_result));h.flush();os.fsync(h.fileno())
print(json.dumps({"status":result["status"],"abstract_cases":len(cases),
                  "continuation_controls":transitions,"mode_branch_maxima":maximum_by_mode,
                  "refusal_controls":len(refusals),"result_sha256":hashlib.sha256((OUT/"RESULT.json").read_bytes()).hexdigest(),
                  "public_result_sha256":hashlib.sha256((OUT/"PUBLIC_RESULT.json").read_bytes()).hexdigest(),
                  "scientific_worlds":0,"entropy_draws":0,"hidden_forwards":0,
                  "cpu_seconds":result["cpu_seconds"],"wall_seconds":result["wall_seconds"]}),flush=True)
