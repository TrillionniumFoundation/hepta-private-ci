"""Latest page reconciliation plus separate public-record checks. No model execution."""
from itertools import permutations
from pathlib import Path
import json
import sys
from scan82 import HERE,check,fold,read
import scan_tree


def get(file):
    return json.loads((HERE/(file+".json")).read_bytes())


def audit(root):
    result = []
    prior = get("scan190")
    earlier = get("snap190")
    for i,record in enumerate(get("snap198")):
        before = json.loads((root/f"heads190-{i}.json").read_bytes())
        current = json.loads((root/f"heads198-{i}.json").read_bytes())
        check(fold(before)==prior[i]["end"])
        sweep = record["sweep"]
        check(not sweep["del"] and set(before)<=set(current))
        check(sorted(sweep["moves"])==sorted([k,a,current[k]] for k,a in before.items() if a!=current[k]))
        check(sorted(sweep["added"])==sorted([k,current[k]] for k in current.keys()-before.keys()))
        check(sweep["main"]==current["main"] and sweep["size"]==len(current))
        check(sweep["distinct"]==len(set(current.values())))
        check(sweep["moves"]==[[c["branch"],c["from"],c["to"]] for c in record["changes"]])
        check(sweep["added"]==[[c["branch"],c["to"]] for c in record["new"]])
        for c in record["new"]:
            # The new branch is based on the preceding snapshot's earlier HIA tip.
            n,k = c["anchor"].split("/",1)
            check(n=="182" and [k,c["from"],before[k]] in earlier[i]["sweep"]["moves"])
        records = record["changes"]+record["new"]
        count,size = 0,0
        for row in records:
            check(row["status"]=="ahead")
            if row["paths"]>=300:
                scan_tree.verify(row,root/"recheck198")
            for p,h in row["docs"]:
                check(not Path(p).is_absolute() and ".." not in Path(p).parts and p.endswith(".md"))
                size += len(read(root/"recheck198"/"delta"/row["to"]/p,h))
                count += 1
        result.append(dict(start=fold(before),end=fold(current),heads=len(current),main=current["main"],
                           unique=sweep["distinct"],moved=len(sweep["moves"]),added=len(sweep["added"]),
                           docs=count,bytes=size,paths=sum(c["paths"] for c in records),
                           commits=sum(c["commits"] for c in records)))
    return result


def accounting(scores):
    check(len(scores)==8)
    v = [n-scores[0] for n in scores]
    cap = [max(0,x) for x in v]
    floors = [[min(cap[t] for t in range(8) if (s&~t).bit_count()<=j)
               for s in range(8)] for j in range(4)]
    finals = []
    for order in permutations((1,2,4)):
        paid = state = 0
        for bit in order:
            paid += max(0,v[state|bit]-v[state])
            state |= bit
        finals.append(paid-cap[7])
    for j,table in enumerate(floors):
        for s,value in enumerate(table):
            check(0<=value<=cap[s])
            for bit in (1,2,4):
                check(value<=table[s|bit])
                if j and s&bit:
                    check(value<=floors[j-1][s&~bit])
    return {"gain":v,"cap":cap,"guaranteed":floors,"final":finals}


def summary(q):
    return [q["gain"][7],max(q["final"]),q["guaranteed"][1][7],q["guaranteed"][2][7]]


def sources(root):
    data = {}
    for k,(i,h,p,b) in get("source198").items():
        check(h in {v["to"] for v in get("snap198")[i]["changes"]})
        check(not Path(p).is_absolute() and ".." not in Path(p).parts and k==Path(p).name)
        data[k] = json.loads(read(root/"recheck198"/"delta"/h/p,b))
    return data


def reports(data,own):
    vt = data["arrival_vt.json"]
    table = data["arrival_accounts.json"]
    accounts = {}
    for part,models in vt["outcomes"].items():
        for label,r in models.items():
            vals = [r[str(i)]["language"] for i in range(8)]
            for name,cut in [("seen",slice(0,4)),("new",slice(4,10)),("all",slice(0,10))]:
                out = accounting([sum(row[cut]) for row in vals])
                check(all(table[part][label][name][k]==v for k,v in out.items()))
                if name=="new":
                    accounts[part+"/"+label]=summary(out)
    streams = {}
    for name,row in own["runs"].items():
        z = accounting([row["by_state"][str(i)] for i in range(8)])
        streams[name] = summary(z)
    stream = data["mass_stream.json"]
    check(stream["checked"]==sum(r["positions"] for r in stream["orders"].values())==5070)
    check(stream["decisions"]==(stream["checked"]-3*6)*3504 and stream["max_abs"]<1e-9)
    for r in stream["orders"].values():
        for k,v in r["remaining"].items():
            check(v==vt["models"][k]["size"])
    pairs = data["massive_match_pairs.json"]["B"]
    check(len({x[0] for x in pairs})==len(pairs))
    counts = [0,0,0,0]
    for _,a,b in pairs:
        check(0<=a<1024 and 0<=b<1024 and not a&b)
        x,y = (a>>4).bit_count(),(b>>4).bit_count()
        counts = [counts[0]+x,counts[1]+y,counts[2]+int(x>y),counts[3]+int(y>x)]
    scores = vt["outcomes"]["t"]["direct"]["7"]["language"]
    direct = sum(scores[4:])
    check(counts==[86,89,50,52] and direct==593)
    peer = data["peer_result.json"]["report"]
    years = list(peer["years"].values())
    check(sum(j["timely"] for j in years)==peer["on_time"]==95)
    check(sum(j["total_ns"] for j in years)==peer["full_ns"])
    check(len(years)*8==peer["slots"]==96 and peer["two_host_complete"] and not peer["timely"])
    check(max(j["max_ns"] for j in years)==peer["missed"][0][2]==4072210230)
    return dict(credit=accounts,local=streams,match=[direct,direct-counts[0]+counts[1]],
                paired=counts,on_time=peer["on_time"],production=False,settlement=False)


if __name__=="__main__":
    root = Path(sys.argv[1])
    print(json.dumps(dict(scan=audit(root),result=reports(sources(root),get("menu_retract_arm"))),
                     sort_keys=True,separators=(",",":")))
