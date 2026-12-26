"""Read aggregate evidence only. Decisions for the next period cannot use its results."""
from itertools import product
import json

from price_memory_review import FIXED,check,load,pin,records,summary,total

WIDTH = (1,2,10)
ARMS = tuple(f"{v}{j}x{width}" for v,j,width in product("FSM",range(2),WIDTH))
PRIMARY = "S1x10"


def width_arm(k):
    return f"S1x{k}"


def cases(label):
    rows = records(label)
    manifest = []
    for w in range(3):
        v = load(f"week_share_{label}{w}.json")
        check(v["code"]==pin("week_share.py") and v["kernel"]==pin("weekly_kernel.json"))
        check(v["label"]==label and v["wave"]==w and len(v["groups"])==10)
        check(set(v["artifacts"])==set(v["versus_primary"])==set(ARMS))
        check(v["versus_primary"][PRIMARY]==[0,0])
        for arm,d in v["artifacts"].items():
            width = int(arm.split("x")[1])
            check(d["bytes"]==28*d["nodes"]+4*48*(10//width))
        for g,arms in enumerate(v["groups"]):
            r = rows[10*w+g]
            check(set(arms)==set(ARMS) and all(type(a)==int and a>=0 for b in arms.values() for a in b))
            for arm,a in arms.items():
                check(len(a)==3 and a[2]==r["G"][2] and a[0]<=185*10**6 and a[1]<=185*28)
                if arm.endswith("0x1"):
                    check(r[arm[:2]][:3]==a)
            r.update(arms)
        for k in (1,2):
            check(v["changed"][f"{k}-10"]==v["versus_primary"][width_arm(k)])
        manifest.append(v)
    return rows,manifest


def next_width(current,settled):
    k = WIDTH.index(current)
    loss,hits = settled[current]
    options = [(x,y,u) for u,(x,y) in settled.items() if abs(WIDTH.index(u)-k)==1 and x<loss and y>=hits]
    return min(options,key=lambda t:(t[0],-t[1],t[2]))[2] if options else current


def lineage(rows,manifest):
    values = [{k:tuple(total(rows[j:j+10],width_arm(k),i) for i in (0,1)) for k in WIDTH} for j in (0,10,20)]
    path = [1]
    rounds = []
    for w in range(2):
        old = path[-1]
        new = next_width(old,values[w])
        path.append(new)
        outcome = values[w+1]
        change = [0,0] if new==old else manifest[w+1]["changed"][f"{min(old,new)}-{max(old,new)}"]
        loss = outcome[new][0]-outcome[old][0]
        hits = outcome[new][1]-outcome[old][1]
        rounds.append(dict(old=old,new=new,change=change,loss=loss,hits=hits,
                           effective=change[0]>0 and loss<0 and hits>=0))
    def pair(sequence):
        return [sum(row[v][i] for row,v in zip(values,sequence,strict=True)) for i in (0,1)]
    achieved = pair(path)
    fixed = {k:pair([k]*3) for k in WIDTH}
    dominates = all(achieved[0]<loss and achieved[1]>=hits for loss,hits in fixed.values())
    return dict(path=path,periods=values,rounds=rounds,total=achieved,fixed=fixed,
                passed=dominates and all(r["effective"] for r in rounds))


def report(label):
    rows,manifest = cases(label)
    best = min(FIXED,key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    previous = {k:[total(rows,k,j) for j in range(3)] for k in ("G",best)}
    results = {}
    for arm in ARMS:
        stats = summary(rows,arm,"G")
        totals = [total(rows,arm,j) for j in range(3)]
        result = dict(counts=stats["groups"],total=totals,delta=[-stats["gain"][0],stats["gain"][1]],
                      period_loss=[-k[0] for k in stats["periods"]],nodes=sum(t["artifacts"][arm]["nodes"] for t in manifest),
                      bytes=sum(t["artifacts"][arm]["bytes"] for t in manifest),
                      vs_primary=[sum(t["versus_primary"][arm][i] for t in manifest) for i in (0,1)],
                      passed=stats["passed"] and totals[0]<previous[best][0] and totals[1]>=previous[best][1])
        results[arm] = result
    interaction = {}
    for v in "FSM":
        interaction[v] = [results[v+"1x10"]["total"][i]-results[v+"0x10"]["total"][i]
                          -results[v+"1x1"]["total"][i]+results[v+"0x1"]["total"][i] for i in range(2)]
    return dict(reference=previous,arms=results,interaction_loss_hits=interaction,
                primary=summary(rows,PRIMARY,"G"),lineage=lineage(rows,manifest),
                passed=results[PRIMARY]["passed"])


if __name__=="__main__":
    print(json.dumps({v:report(v) for v in ("retention","coverage")},sort_keys=True,indent=2))
