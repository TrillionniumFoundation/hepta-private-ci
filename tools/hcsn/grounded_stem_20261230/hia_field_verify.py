"""Standard-library counterfactual selection and evidence checks. Does not run the VM."""
import json
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from struct import pack
if __package__:
    from . import hia_readout_verify as ancestor
else:
    import hia_readout_verify as ancestor
BASE=ancestor.BASE
HERE=Path(__file__).resolve().parent
need=ancestor.need


def hash_json(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def state_hash(core,alpha):
    return hash_json(["hepta.field.alpha.v1",core,alpha])


def judge(item):
    result=[]
    for key in ("proposal","audit"):
        rows=item[key]
        utility=[g-6*w for _,w,u,g in rows]
        need(utility==[r[0] for r in rows],"utility")
        ok=[int(r[0]>rows[0][0] and r[1]<=rows[0][1] and r[2]<=rows[0][2]) for r in rows]
        result.append((utility,ok))
    candidates=[i for i,ok in enumerate(result[0][1]) if ok]
    winner=min(candidates,key=lambda j:(-result[0][0][j],item["proposal"][j][1],j)) if candidates else 0
    return winner,winner if result[1][1][winner] else 0,[x[0] for x in result],[x[1] for x in result]


def verify_usage(u):
    need(u["rows"]>0 and u["calls"]==(u["rows"]+255)//256 and
         u["padding"]==256*u["calls"]-u["rows"] and
         0<u["peak"]<=307741 and 0<u["ticks"]<=u["calls"]*u["peak"] and u["elapsed_ns"]>0,"usage")


def extra(alpha):
    sites=((48,52,23),(50,30,32),(21,53,59))
    words=[]
    for i in range(36):
        cols=sites[(i//3)%3]
        a=alpha[i%3]
        for c in range(60):
            words.append(a if c==cols[i%3] else -(a//2) if c in cols else 0)
    return sha256(pack("<2160q",*words)).hexdigest()


def audit(d,c):
    plan=json.loads((BASE/"bind_plan.json").read_bytes())
    ref=json.loads((BASE/"bind_results.json").read_bytes())
    prior=json.loads((ancestor.HERE/"hia_readout_results.json").read_bytes())
    ancestor.audit(prior,json.loads((ancestor.HERE/"hia_readout_controls.json").read_bytes()))
    need(d["origin"]==c["source"]==prior["pins"] and d["inputs"]==prior["sources"]
         and d["groups"]==prior["groups"] and not any((d["production"],c["production"],
             d["device_actions"],c["device_actions"],d["physical_trunk_rerun"])),"scope")
    need(d["code"]=={k:ancestor.digest(HERE/k) for k in ("hia_field.py","hia_field_eval.py")}
         and c["code"]=={**d["code"],"hia_field_controls.py":ancestor.digest(HERE/"hia_field_controls.py")},
         "source")
    core=d["core"]["sha256"]
    need(core==c["core"]=="2996a39861018356c7ed4f50f48823a85411f6babbda161d82add5f8451fd141"
         and d["core"]["size"]==2496068 and d["core"]["functions"]["batch"]["parameters"]==2051
         and d["core"]["functions"]["edit"]["parameters"]==82,"fixed program")
    votes={}
    for v in d["selectors"]:
        key,j=v["name"],v["op"]
        source=plan["settings"][key]["log"][j]
        counts=[[a[1:] for a in source[k]] for k in ("proposal","audit")]
        suggested,use,utility,masks=judge(source)
        need(v["count_sha"]==hash_json(counts) and v["suggest"]==source["suggest"]==suggested
             and v["use"]==use and v["utility"]==utility and v["masks"]==masks
             and v["steps"]==1104 and source["use"]==(suggested if key=="loose" else use),
             "HIA vote")
        previous=votes[(key,j-1)]["state"] if j else [0,0,0]
        need(v["state"]==previous[:j]+[use]+previous[j+1:] and (key,j) not in votes,"sequence")
        votes[(key,j)]=v
    need(len(votes)==21,"selection count")
    states=[]
    table=plan["writes"]["parent_table"]
    key=state_hash(core,[0,0,0])
    request_hashes=[votes[("main",j)]["count_sha"] for j in range(3)]
    cursor=hash_json(["field.demo.v1",core,request_hashes])
    need(c["host"]["genesis"]==cursor and c["host"]["reset"] and c["host"]["rejected"]==13,
         "cursor")
    tx=d["transactions"]
    allcosts=[tx["initial"],tx["reset_cost"]]
    for j,(row,original,guarded) in enumerate(zip(tx["steps"],plan["writes"]["steps"],
                                                   c["host"]["history"],strict=True)):
        answer={k:x for k,x in votes[("main",j)].items() if k not in ("name","op","count_sha")}
        next_key=state_hash(core,original["prefix"])
        need(row["decision"]==answer and row["op"]==j and row["counts"]==request_hashes[j]
             and row["state"]==guarded["alpha"]==original["prefix"]==answer["state"]
             and row["state_before"]==(states[-1] if states else [0,0,0])
             and row["before"]==row["undo"]==key and row["after"]==row["replay"]==next_key,
             "field chain")
        next_cursor=hash_json([cursor,j,request_hashes[j],answer,core])
        need(guarded["origin"]==cursor and guarded["after"]==next_cursor!=cursor,"no-op identity")
        need(row["before_table"]==row["back_table"]==table and row["original_physical"]==original["after"]
             and row["after_table"]==row["again_table"]==original["logical"]
             and row["changed"]==original["changed"]==[36,0,12][j]
             and row["changed_rows"]==[12,0,12][j],"readback")
        states.append(row["state"])
        allcosts+=row["calls"]
        cursor,table,key=next_cursor,row["after_table"],next_key
    need(len(allcosts)==11 and tx["reset"]==plan["writes"]["parent_table"],"reset")
    for u in allcosts:
        verify_usage(u)
        need(u["rows"]==982,"sweep")
    arms=d["replay"]["arms"]
    need(set(arms)==set(ref["seals"])==set(d["replay"]["audits"])==set(d["versions"]),"arms")
    actual=0
    calls=0
    for name,a in arms.items():
        alpha=ref["seals"][name]["alpha"]
        need(d["versions"][name]==alpha,"parameter identity")
        check=d["replay"]["audits"][name]
        need(check["seal"]==ref["seals"][name] and check["tally"]==ref["all"]["scores"][name]["total"]
             and check["joint"]==ref["all"]["scores"][name]["joint"],"version")
        if "alias" in a:
            need(arms[a["alias"]]["alpha"]==alpha,"alias")
            continue
        need(a["alpha"]==alpha and ancestor.valid(a["all_outputs"]),"data")
        if name=="main":
            need(a["all_outputs"]==prior["main"]["all_outputs"],"64 channels")
        affected=46056 if name=="main" else sum(x for i,x in enumerate(ref["hits"][1:])
                                      if alpha[i%3]!=d["versions"]["main"][i%3])
        u=a["usage"]
        verify_usage(u)
        need(a["effective_rows"]==affected==u["rows"]+a["unique_reuse"]
             and a["unchanged_reuse"]+affected==46056 and a["unique_reuse"]>=0,"projection")
        actual+=u["rows"]
        calls+=u["calls"]
    need(len(c["bounds"])==10 and len(c["policy"]["cases"])==9 and
         c["policy"]["primitive_overwrites_visited_target"],"bounds")
    need(len(c["coverage"])==13 and all(set(row["alpha"][j] for row in c["coverage"])==set(range(13))
        for j in range(3)) and all(row["hash"]==extra(row["alpha"]) for row in c["coverage"]),
        "field response")
    need(actual==51284 and calls==205 and len([1 for x in arms.values() if "usage" in x])==10,
         "independent execution")
    return dict(versions=len(arms),vm_rows=actual,batches=calls,selections=len(votes),
                parameter_sweeps=len(allcosts),accepted_edits=2,refused_edits=1)


if __name__=="__main__":
    d,c=[json.loads((HERE/("hia_field_"+k+".json")).read_bytes()) for k in ("results","controls")]
    print(audit(d,c))
    cases=[("core","size"),("transactions","steps",1,"changed"),("selectors",0,"suggest"),
           ("transactions","steps",2,"after"),("replay","arms","main","effective_rows"),
           ("replay","audits","parent","joint"),("replay","arms","main","usage","ticks")]
    for route in cases:
        forged=deepcopy(d)
        row=forged
        for k in route[:-1]:
            row=row[k]
        row[route[-1]]=1 if row[route[-1]]==0 else 0
        try:
            audit(forged,c)
        except ValueError:
            continue
        raise AssertionError("mutation accepted")
    print("altered records rejected",len(cases))
