"""Read-only independent bookkeeping over sealed baseline evidence; no model/root evaluation."""
from fractions import Fraction as F
from itertools import permutations
import hashlib
import json
import math

KINDS = ("text", "image", "speech", "video")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
MAX = (32, 2, 2, 8)
LIMITS = (4726272, 28, 619, 68688)
PRICES = (100, 1000000, 100000, 100)
LOSSES = (6000000000, 3000000000, 4000000000, 5000000000)
COST = {"text.initialize": (1048576,1,64,0), "text.advance": (16384,1,1,0),
    "text.readout": (0,0,0,1), "image.initialize": (254464,1,28,0),
    "image.readout": (58368,1,0,3136), "speech.initialize": (655360,1,64,0),
    "speech.readout": (270336,1,0,16384), "video.initialize": (729088,1,256,0),
    "video.advance": (182272,1,64,0), "video.readout": (229376,1,0,12288),
    "wait": (0,0,0,0)}
POLICIES = ["ndu"] + ["priority_"+"_".join(p) for p in permutations(KINDS)] + [
    "greedy_completion_per_remaining_mac", "all_wait"]
WORDS = ["3ff0000000000000","3f947ae147ae147b","3f747ae147ae147b",
    "3fb999999999999a","4010000000000000","3f947ae147ae147b"]

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()

def vec(x):
    return tuple(x[k] for k in AXES)

def add(a,b):
    return tuple(x+y for x,y in zip(a,b))

def label(k,p):
    if p == MAX[KINDS.index(k)]:
        return None
    return k+"."+("initialize" if p == 0 else "advance" if k in ("text","video") and p%2 == 0 else "readout")

def cumulative(k,p):
    out = (0,0,0,0)
    for i in range(p):
        out = add(out,COST[label(k,i)])
    return out

def spent(p):
    return tuple(sum(cumulative(k,x)[i] for k,x in zip(KINDS,p)) for i in range(4))

def holding(p):
    total = 0
    for k,x,m in zip(KINDS,p,MAX):
        for i in range(x,m):
            rate = F.from_float(.02)*sum(a*b for a,b in zip(COST[label(k,i)],PRICES))
            total += -(-rate.numerator//rate.denominator)+256
    return total

def services(p,slot,tail):
    if tail:
        return []
    quota = 80-1-slot-sum(p)
    remaining = tuple(a-b for a,b in zip(LIMITS,spent(p)))
    result = []
    for i,k in enumerate(KINDS):
        action = label(k,p[i])
        if action is None or any(a>b for a,b in zip(COST[action],remaining)):
            continue
        after = list(p);after[i] += 1
        unfinished = sum(x<m for x,m in zip(after,MAX))
        if quota-2 >= 35-slot+(unfinished+2 if unfinished else 1):
            result.append(action)
    return result

def fixed_choice(policy,p,slot,tail):
    legal = services(p,slot,tail)
    if tail or policy == "all_wait" or not legal:
        return "wait"
    if policy.startswith("priority_"):
        order = policy[9:].split("_")
        return min(legal,key=lambda a:order.index(a.split(".")[0]))
    best = None; ratio = None
    for action in legal:
        k = action.split(".")[0];i = KINDS.index(k)
        rem = cumulative(k,MAX[i])[0]-cumulative(k,p[i])[0]
        value = F(LOSSES[i],max(1,rem))
        if ratio is None or value>ratio:
            best,ratio = action,value
    return best

def trajectory(t,check):
    policy = t["policy"];p = [0,0,0,0];tail = False
    physical = [];fees = 0;admissions = [];ops = 1
    check(policy+"/36slots",len(t["slots"]) == 36)
    for slot,row in enumerate(t["slots"]):
        action = row["action"]; before = list(p)
        check(policy+"/slot-order/"+str(slot), row["slot"] == slot and row["progress_before"] == p)
        check(policy+"/legal/"+str(slot),action == "wait" or action in services(p,slot,tail))
        if policy != "ndu":
            check(policy+"/fixed-choice/"+str(slot), action == fixed_choice(policy,p,slot,tail))
        price = sum(a*b for a,b in zip(COST[action],PRICES))
        check(policy+"/fee/"+str(slot),row["fee_ticks"] == 1000000+holding(p)+price)
        fees += row["fee_ticks"]
        if action != "wait":
            k = action.split(".")[0];p[KINDS.index(k)] += 1;ops += 2
            check(policy+"/one-physical/"+str(slot),len(row["physical_records"]) == 1)
            record = row["physical_records"][0];physical.append(record)
            check(policy+"/physical-cost/"+str(slot),
                record["action"] == action.split(".")[1] and record["process_id"] == k
                and record["outcome"] == ("stopped" if p[KINDS.index(k)] == MAX[KINDS.index(k)] else "succeeded") and vec(record["quoted_cost"]) == COST[action]
                and vec(record["observed_cost"]) == COST[action])
            check(policy+"/finite-time/"+str(slot),all(math.isfinite(record[n]) and record[n]>=0
                  for n in ("numerical_kernel_seconds","serialization_seconds")))
            if COST[action][1]:
                admissions.append(dict(kind=k,slot=slot,used=ops,
                    remaining=dict(zip(AXES,(a-b for a,b in zip(LIMITS,spent(p)))))))
        else:
            check(policy+"/wait-no-model/"+str(slot),row["physical_records"] == [])
            tail = True;ops += 1
        check(policy+"/phase-after/"+str(slot),row["progress_after"] == p
              and row["tail_mode"] == tail and row["tail_remaining"] == (35-slot if tail else 0))
    unfinished = sum(x<m for x,m in zip(p,MAX))
    terminal = sum(v for x,m,v in zip(p,MAX,LOSSES) if x<m)+1000000*(unfinished+1)
    expected_ops = 1+36+sum(p)+unfinished+2
    check(policy+"/final-cost",t["progress"] == p and vec(t["physical_work"]) == spent(p)
          and t["generation_slot_fee_sum_ticks"] == fees and t["terminal_loss_ticks"] == terminal
          and t["used_owner_operations"] == expected_ops <= 80)
    owner = t["owner"];run = owner["run"];op = owner["operations"];members = owner["processes"]
    check(policy+"/owner-count",len(op) == expected_ops == run["used_operations"]
          and len(members) == 5 and run["maximum_operations"] == 80)
    check(policy+"/owner-balance",vec(run["initial"]) == LIMITS
          and vec(run["remaining"]) == tuple(a-b for a,b in zip(LIMITS,spent(p)))
          and tuple(sum(z["ticket"]["cost"][a] for z in op) for a in AXES) == spent(p))
    check(policy+"/owner-final-state",all(x["epoch"] == 0 and x["status"] == "stopped"
          and x["pending_operation"] is None for x in members)
          and len({x["operation_id"] for x in op}) == expected_ops
          and all(x["outcome"] in ("succeeded","stopped") for x in op))
    check(policy+"/causal-events",all(row["sequence"] == i+1 for i,row in enumerate(owner["events"])))
    for k,b in t["full_bindings"].items():
        matches = [x for x in members if x["process_id"] == k]
        check(policy+"/full-binding/"+k,len(matches) == 1 and matches[0]["binding"] == b
              and b["objective_digest"] == run["objective"])
    byop = {x["operation_id"]:x for x in op}
    for r in physical:
        o = byop[r["operation_id"]]
        check(policy+"/physical-admission/"+r["operation_id"],o["process_id"] == r["process_id"]
              and o["ticket"]["action"] == r["action"] and o["ticket"]["cost"] == r["quoted_cost"]
              and o["result_digest"] == r["state_digest"])
    return dict(policy=policy,progress=p,physical_work=dict(zip(AXES,spent(p))),
        used_owner_operations=expected_ops,slot_fee_ticks=fees,terminal_loss_ticks=terminal,
        setup_fee_ticks=t["setup_fee_ticks"],admissions=admissions)

def inspect_native(raw,graph,input_raw,check,prefix):
    lines = [x.split("\t") for x in raw.decode("ascii").splitlines()]
    check(prefix+"/framing",raw.endswith(b"\n") and b"\r" not in raw and b" " not in raw)
    check(prefix+"/header",lines[0] == ["HEPTA_FINITE_NDU_DAG_RESULT_V1"]
        and lines[1] == ["BIND",*(graph["bindings"][k] for k in
            ("objective_digest","model_generation","cost_schema_digest","state_map_digest"))]
        and lines[2] == ["INPUT",hashlib.sha256(input_raw).hexdigest()]
        and lines[3] == ["PROFILE",*WORDS] and lines[4] == ["COUNTS","38","334","333"]
        and lines[6] == ["AUTHORITY","DENY_ALL"])
    root = lines[5];check(prefix+"/work",root[0:2] == ["ROOT","0"] and 0<int(root[7])<=10000000)
    edges = [[] for _ in graph["nodes"]]
    for a in graph["actions"]:
        edges[a["state_id"]].append(a)
    states=[];actions=[];at=7
    for node,ee in zip(graph["nodes"],edges):
        row = lines[at];at += 1
        check(prefix+"/state-order/"+str(node["id"]),
            row[:3] == ["STATE",str(node["id"]),str(node["layer"])] and len(row) == 8)
        values = list(map(float,row[4:]));opt,pol = values[:2],values[2:]
        check(prefix+"/state-bounds/"+str(node["id"]),
            -4<=opt[0]<=opt[1]<=0 and -4<=pol[0]<=pol[1]<=0 and opt[1]>=pol[0])
        current = []
        for edge in ee:
            r=lines[at];at+=1;v=list(map(float,r[3:]))
            check(prefix+"/action/"+str(edge["state_id"])+"/"+str(edge["local_index"]),
                r[:3] == ["ACTION",str(edge["state_id"]),str(edge["local_index"])]
                and len(r)==5 and -4<=v[0]<=v[1]<=0)
            current.append(v);actions.append(v)
        if current:
            best=max(range(len(current)),key=lambda i:current[i][0])
            check(prefix+"/choice/"+str(node["id"]),row[3] == str(best)
                and opt == [current[best][0],max(v[1] for v in current)])
        else:
            exact=F(node["terminal_value_ticks"],10000000000)
            check(prefix+"/terminal/"+str(node["id"]),row[3]=="-" and pol==opt
                and F.from_float(opt[0])<=exact<=F.from_float(opt[1]))
        states.append(dict(optimal=opt,policy=pol,choice=row[3]))
    gap=float(root[6])
    check(prefix+"/root-and-end",at==len(lines) and list(map(float,root[2:4]))==states[0]["optimal"]
        and list(map(float,root[4:6]))==states[0]["policy"]
        and gap>=max(0,states[0]["optimal"][1]-states[0]["policy"][0]))
    return dict(states=states,actions=actions,work=int(root[7]),gap=gap)

def inspect_reference(ref,comparisons,records,intervals,check):
    check("reference/counts",ref["lookup_count"]==len(ref["lookups"])==len(ref["request_attempts"])==999
        and ref["unique_root_count"]==len(ref["roots"])==633 and ref["profile_words"]==WORDS)
    check("reference/scope",ref["formal_floating_point_enclosure_claim"] is False
        and F(ref["root_residual_target"])==F(1,10**80) and F(ref["interval_comparison_slack"])==F(1,10**70))
    cache={};index=0
    for record,answer in zip(records,ref["all_values"]):
        check("reference/order/"+record["policy"],record["policy"]==answer["policy"])
        value=-F(record["terminal_loss_ticks"],10000000000)
        sequence=[(record["policy"]+":slot:"+str(x["slot"]),x["fee_ticks"]) for x in reversed(record["slots"])]
        sequence.append((record["policy"]+":setup",record["setup_fee_ticks"]))
        generation=None
        for label_,fee in sequence:
            lookup=ref["lookups"][index];attempt=ref["request_attempts"][index]
            rhs=F(lookup["rhs"]);root=ref["roots"][lookup["root_index"]]
            check("reference/request/"+str(index),lookup["index"]==index and lookup["label"]==label_
                and attempt["label"]==label_ and attempt["rhs"]==lookup["rhs"] and attempt["status"]=="returned"
                and abs(rhs-(value-F(fee,10000000000)))<=F(1,10**98)
                and F(root["rhs"])==rhs and F(root["value"])==F(attempt["value"]))
            check("reference/cache/"+str(index),lookup["cache_hit"]==(rhs in cache)
                and (rhs not in cache or cache[rhs]==lookup["root_index"]))
            cache[rhs]=lookup["root_index"];value=F(root["value"]);index+=1
            if label_.endswith(":slot:0"):
                generation=value
        check("reference/stored-values/"+record["policy"],generation==F(answer["generation"])
            and value==F(answer["full_setup"]))
    check("reference/distinct-RHS",len(cache)==633 and set(cache.values())==set(range(633)))
    for i,row in enumerate(ref["roots"]):
        lo,hi=map(F,row["initial_bracket"]);v=F(row["value"])
        check("reference/root-evidence/"+str(i),row["index"]==i and row["decimal_precision"]==100
            and 1<=row["iteration_count"]<=80 and lo<=v<=hi and -4<=v<=0
            and abs(F(row["residual"]))<=F(1,10**80)
            and row["diagnostic_float_is_not_an_enclosure"] is True)
    check("reference/54-count",comparisons["comparisons"]==len(comparisons["rows"])==54 and comparisons["passed"])
    rows=iter(comparisons["rows"])
    for x,y in zip(intervals,ref["all_values"]):
        for kind in ("generation","full_setup"):
            r=next(rows);lo,hi=map(F.from_float,x[kind]);point=F(y[kind])
            check("reference/point-interval/"+x["policy"]+"/"+kind,
                r["policy"]==x["policy"]==y["policy"] and r["kind"]==kind and r["passed"]
                and F(r["native_low"])==lo and F(r["native_high"])==hi and F(r["reference"])==point
                and lo-F(1,10**70)<=point<=hi+F(1,10**70))
    return dict(lookups=999,unique_roots=633,comparisons=54,
        nonlinear_functions_evaluated_during_review=0,stored_residuals_not_recomputed=True)
