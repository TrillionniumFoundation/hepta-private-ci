"""Reconcile the two device runs, the local replay and the enrollment of every route."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from route_worker import canonical,require,routes,LENGTH
from route_relay import simulate

ROOT = Path(__file__).resolve().parent


def gain(v,u,dialogs):
    # Comparing v relative to u.
    return dict(fewer_false=u[0]-v[0],more_misses=v[1]-u[1],
                more_failed=(dialogs-v[2])-(dialogs-u[2]))


def analyze(r):
    def ba(row,a,b):
        return 1-(F(row[0],b)+F(row[1],a))/2
    values = []
    for i,s in enumerate(r["results"]):
        a = s["positive"]
        b = s["positions"]-a
        l = s["pooled"]
        m,n = l["mean3"],l["mean1"]
        require(m[0]+m[1]-(n[0]+n[1])==s["paired"][1]-s["paired"][0],"paired loss")
        paths = [p for j in range(1,4) for p in routes(j,str(i))]
        require(set(s["per"])==set(paths),"permutations")
        by_length = {}
        for j in range(1,4):
            stats = [ba(s["per"][p],a,b) for p in paths if len(p)==j]
            by_length[str(j)] = [str(min(stats)),str(sum(stats)/len(stats)),str(max(stats))]
        values.append(dict(change=gain(m,n,s["dialogs"]),
                           local_balanced_delta=str(ba(m,a,b)-ba(n,a,b)),
                           individual_routes=by_length))
    require(sum(v["change"]["fewer_false"] for v in values)==19,"fewer false calls")
    require(sum(v["change"]["more_misses"] for v in values)==24,"more misses")
    require(sum(v["change"]["more_failed"] for v in values)==11,"whole dialogues")
    return dict(by_recipient=values,equal_recipient_delta=str(
        sum(F(v["local_balanced_delta"]) for v in values)/4))


def evidence(folder,local):
    logs = json.loads((folder/"logs.json").read_bytes())
    require(len(logs)==44,"worker coverage")
    ids = set()
    summary = {}
    for row in logs:
        i,tag = row["rank"],row["tag"]
        require((i,tag) not in ids and i in range(4) and row["complete"] and
                row["job_status"]=="succeeded","terminal state")
        ids.add((i,tag))
        if tag.startswith("route26") and tag.endswith(("reply","loss")):
            cached,length,digest = json.loads(row["meta"])
            require(cached==(tag=="route26a1reply"),"repeat binding")
            run,phase = tag[7],int(tag[8])
            b = (folder/run/f"reply-{phase}-{i}.json").read_bytes()
            require(length==len(b) and digest==sha256(b).hexdigest(),"device result")
            require(row["output"]==(7 if tag.endswith("loss") else length+1),"payload")
        summary.setdefault(tag,[0,0,0])
        summary[tag] = [v+row[k] for v,k in zip(summary[tag],("input","output","stderr"),strict=True)]
    tags = {"rstage26","route26a1loss","route26a4neg"}
    tags.update(f"route26{x}{i}reply" for x in "ab" for i in range(1,5))
    require(ids=={(i,k)for i in range(4)for k in tags},"physical coverage")
    for run in "ab":
        output = json.loads((folder/run/"receipt.json").read_bytes())
        require(output.pop("local") is None and output=={k:v for k,v in local.items() if k!="local"},
                "peer and host comparison")
    require(len(local["hashes"])==40 and local["bytes"]["output"]==40*LENGTH,"transport")
    return dict(jobs=len(logs),sizes_by_wave=summary,local_inputs=sum(
        p["bytes"] for p in local["partition"]["peers"]),device_runs=2,
        waves=["input_script","stdout","stderr"],
        packet_manifest=sha256(canonical(local["hashes"])).hexdigest(),
        sources={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in
                 ("route_worker.py","route_relay.py","route_conductor.py","route_pack.py",
                  "integer_verify.py","neuron_workspace.py","ROUTE_PLAN.md")})


def main(folder):
    result = simulate(folder)
    extra = evidence(folder,result)
    print(json.dumps(dict(transport=extra,changes=analyze(result)),sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
