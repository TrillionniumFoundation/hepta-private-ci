"""Fixed branch outputs. Score online choices, offline alternatives, and both nuisance paths."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from open_decoder import body,require
from open_school import execute
from open_tasks import LETTERS,examples
from open_teacher import import_fixture
from route_panel import locked,pairs,stamp
from route_policy import METHODS,choose,sum_rows,support,vocab,worth
from transfer_inputs import digest,pack

ARMS = ("lexical","semantic","priced")


def targets(rows):
    return [pack(g) for k,x,g in rows]


def score(y,p,visits):
    require(len(y)==len(p)==len(visits)==512,"size")
    result = [worth(a,b,m) for a,b,m in zip(y,p,visits,strict=True)]
    groups = [sum_rows(result[i:i+64]) for i in range(0,512,64)]
    total = sum_rows(result)
    require(total==sum_rows(groups),"group price")
    return dict(total=total,families=groups,plan=digest(p))


def section(h,y,a,b,thresholds):
    plans = {}
    routes = {}
    stats = {}
    for key,t in thresholds.items():
        flags = [choose(v,t) for v in h]
        p = [b[i] if flag else a[i] for i,flag in enumerate(flags)]
        routes[key] = flags
        plans[key] = p
        stats[key] = score(y,p,flags)
    picked = []
    for i,label in enumerate(y):
        w0,w1 = worth(label,a[i],0),worth(label,b[i],1)
        picked.append(int(w1[0]>w0[0]))
    perfect = score(y,[b[i] if v else a[i] for i,v in enumerate(picked)],picked)
    require(all(perfect["total"][0]>=v["total"][0] for v in stats.values()),"oracle")
    clear = stats["priced"]["total"][0]>max(stats[k]["total"][0] for k in ARMS[:2])
    return plans,routes["priced"],dict(routes=stats,oracle=perfect,pass_gate=clear)


def paths(u,v,old,new):
    # Each sequence is a vector of cost and task outcomes, indexed by the branch.
    # Twice the effects avoid fractions. Interaction is split evenly over the two paths.
    before,after = u[old],v[new]
    model = [a-b+c-d for a,b,c,d in zip(v[old],u[old],v[new],u[new],strict=True)]
    policy = [a-b+c-d for a,b,c,d in zip(u[new],u[old],v[new],v[old],strict=True)]
    delta = [b-a for a,b in zip(before,after,strict=True)]
    require(all(2*x==y+z for x,y,z in zip(delta,model,policy,strict=True)),"additive split")
    return delta,model,policy


def effects(g,flags,plans,h):
    old,new = flags
    a,b = plans
    delta = []
    switches = [[0,0],[0,0]]
    change = [0,0]
    for i,(label,j,k) in enumerate(zip(g,old,new,strict=True)):
        switches[j][k] += 1
        change[int(j!=k)] += int(a["priced"][i]!=b["priced"][i])
        orig = [worth(label,a[name][i],r) for r,name in enumerate(ARMS[:2])]
        noisy = [worth(label,b[name][i],r) for r,name in enumerate(ARMS[:2])]
        delta.append(paths(orig,noisy,j,k))
    total = [sum_rows(block) for block in zip(*delta,strict=True)]
    return dict(transition=switches,changed_action=change,delta=total[0],
                twice_branch=total[1],twice_route=total[2],support_total=list(map(sum,h)))


def compare(actions,metadata):
    expected = stamp()
    policy = locked()
    require(set(actions)==set(METHODS) and metadata["registry"]==expected
            and metadata["outputs"]==digest(actions) and metadata["calibration"]==policy["source"],"binding")
    terms = vocab()
    groups = pairs()
    h = [[support(x,terms) for k,x,g in rows] for rows in groups]
    require(digest(h[0]+h[1])==expected["lookup"],"support")
    a,b = (actions[k] for k in METHODS)
    require(len(a)==len(b)==1024 and all(type(v) is int and 0<=v<16 for v in a+b),"outputs")
    y = targets(groups[0])
    require(y==targets(groups[1]),"same goals")
    p,f,m = zip(*(section(h[j],y,a[j*512:(j+1)*512],b[j*512:(j+1)*512],policy["thresholds"])
                  for j in (0,1)),strict=True)
    require(digest(f[0]+f[1])==metadata["selected"] and sum(f[0]+f[1])==metadata["calls"],"gating")
    pair = effects(y,f,p,h)
    before,after = [row["routes"]["priced"]["total"] for row in m]
    require(pair["delta"]==[v-u for u,v in zip(before,after,strict=True)],"contrast")
    return groups,p,dict(baseline=m[0],context=m[1],pairs=pair,clear=all(v["pass_gate"] for v in m))


async def sdk(f,groups,plans,report):
    for group,p,name in zip(groups,plans,("baseline","context"),strict=True):
        for arm in ARMS:
            commands = ["".join(t for i,t in enumerate(LETTERS[:4]) if v>>i&1) for v in p[arm]]
            result = await execute(f,list(examples())[:64]+group,commands)
            measure = report[name]["routes"][arm]
            require(result==[512,*measure["total"][4:6]],"SDK results")
            measure["sdk"] = result
            print(name,arm,*result,flush=True)
    return report


if __name__=="__main__":
    d = Path(sys.argv[1])
    x = json.loads((d/"actions.json").read_bytes())
    metadata = json.loads((d/"profile.json").read_bytes())
    rows,choices,data = compare(x,metadata)
    result = asyncio.run(sdk(import_fixture(),rows,choices,data))
    raw = body(result)+b"\n"
    with (d/"receipts.json").open("xb") as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest(),flush=True)
