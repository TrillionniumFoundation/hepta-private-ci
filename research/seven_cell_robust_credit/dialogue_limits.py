"""Re-score the released predictions and compute exact hindsight ceilings within each information set."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
REV="e852981ae34990f4358979625854259302feaa78"
PIN="f998fbeaccb43d7ba8488a0f0fa03b0b5f8a063a627127ad64272151eb9ebf33"
ARMS=("cell","boost","coarse","leaf","free","full","fixed","margin","Bmargin","selected")


def require(x):
    if not x:
        raise ValueError("dialogue evidence")


def hashfile(p):
    return sha256(p.read_bytes()).hexdigest()


def raw_turns(repo):
    cmd=["git","-C",repo,"--no-lazy-fetch","show"]
    schema=json.loads(subprocess.check_output(cmd+[REV+":test/schema.json"]))
    trans={(s["service_name"],a["name"]) for s in schema for a in s["intents"] if a["is_transactional"]}
    for i in range(1,35):
        raw=json.loads(subprocess.check_output(cmd+[f"{REV}:test/dialogues_{i:03}.json"]))
        for d in raw:
            prior=[]
            for u in d["turns"]:
                if u["speaker"]=="SYSTEM":
                    true=sorted((v["service"],v["service_call"]["method"]) for v in u["frames"] if v.get("service_call"))
                    yield i,tuple(true),trans,prior[:-1][-3:]
                prior.append(u["utterance"])


def threshold(sums):
    value=best=0
    for m in sorted(sums):
        value+=sums[m]
        best=max(best,value)
    return best


def run(repo,root):
    report=HERE/"dialogue_c.json"
    require(hashfile(report)==PIN)
    record=json.loads(report.read_bytes())
    issued=json.loads((HERE/"dialogue_c_orders.json").read_bytes())
    require(hashfile(root/"route.json")==issued["request"])
    route=json.loads((root/"route.json").read_bytes())
    require(hashfile(root/"orders"/"proposals")==route["sha"])
    proposals=[json.loads(x) for x in (root/"orders"/"proposals").read_bytes().splitlines()]
    order={}
    for a in ARMS:
        path=root/"orders"/(a+".bin")
        require(hashfile(path)==route["orders"][a])
        order[a]=path.read_bytes()
        require(len(order[a])==len(proposals))
        ticket=root/(a+".json")
        require(hashfile(ticket)==issued["results"][a]["answer"])
        require(hashfile(root/a/"actions")==json.loads(ticket.read_bytes())["answers"])
    def replies(a):
        with (root/a/"actions").open("rb") as f:
            for i,row in enumerate(f):
                j,v=json.loads(row)
                require(i==j)
                yield tuple(map(tuple,v))
    calls={k:replies(k) for k in ARMS}
    grouping={k:Counter() for k in ("all","type","coarse","leaf","margin","free_action","leaf_margin")}
    attribution={k:Counter() for k in ("boost","coarse","full")}
    shifts={k:Counter() for k in attribution}
    charges=defaultdict(Counter)
    comparisons=Counter()
    seen=0
    for (idx,base,margin,novel,group),(file,actual,trans,past) in zip(proposals,raw_turns(repo),strict=True):
        require(idx==seen)
        seen+=1
        answers={k:next(f) for k,f in calls.items()}
        require(answers["free"]==tuple(map(tuple,base)) and order["full"][idx]==int(bool(past)))
        correct={k:int(ans==actual) for k,ans in answers.items()}
        size=len(json.dumps(past,sort_keys=True,separators=(",",":")).encode())+1
        for k in ARMS:
            bit=order[k][idx]
            require(bit in (0,1) and answers[k]==answers["full" if bit else "free"])
            tx=bool(answers[k]) and answers[k][0] in trans
            charges[k].update(dict(correct=correct[k],net=32*correct[k]-bit,bytes=size*bit,orders=bit,
                                   calls=int(bool(answers[k])),targets=len(actual),
                                   hits=int(bool(answers[k]))*correct[k],wrong_transaction=int(tx)*(1-correct[k])))
        if not past:
            continue
        x=32*(correct["full"]-correct["free"])-1
        for tag,g in zip(grouping,[0,group//128,group//8,group,margin,answers["free"],(group,margin)],strict=True):
            grouping[tag][g]+=x
        for k in attribution:
            gap=order["cell"][idx]-order[k][idx]
            if gap:
                cause="extra" if gap>0 else "omitted"
                label="fix" if x>0 else "harm" if x< -1 else "same"
                attribution[k][cause+"_"+label]+=1
                attribution[k][cause+"_score"]+=gap*x
                shifts[k][file]+=gap*x
            else:
                attribution[k]["agreed"]+=1
            require(gap*x==32*(correct["cell"]-correct[k])-gap)
        comparisons[order["cell"][idx],x]+=1
    require(seen==42297 and all(next(f,None) is None for f in calls.values()))
    totals=record["summary"]["overall"]
    for arm,metrics in charges.items():
        require(all(totals[arm][k]==value for k,value in metrics.items()))
    for arm,a in attribution.items():
        require(a["extra_score"]+a["omitted_score"]==totals["cell"]["net"]-totals[arm]["net"])
    floor=totals["free"]["net"]
    ceilings={tag:dict(cells=len(rows),net=floor+sum(max(0,v) for v in rows.values()))
              for tag,rows in grouping.items()}
    ceilings["one_threshold"]=dict(net=floor+threshold(grouping["margin"]))
    gain=totals["cell"]["net"]-totals["full"]["net"]
    price=Q(32*(totals["full"]["correct"]-totals["cell"]["correct"]),
            totals["full"]["orders"]-totals["cell"]["orders"])
    return dict(source=hashfile(Path(__file__)),evidence=PIN,rows=seen,independent_scores=dict(charges),
                hindsight=ceilings,attribution=attribution,files=shifts,relative_to_full=gain,minimum_price=str(price),
                statuses=[dict(ordered=bool(k),delta=d,count=v) for (k,d),v in sorted(comparisons.items())])


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
