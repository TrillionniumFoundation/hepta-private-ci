"""Compare only frozen choices. Check the transcript constraints before using C."""
from collections import Counter
from itertools import combinations,product
import json

from price_memory_review import FIXED,check,load,pin,summary,total
from price_dual_capacity import advance,table
from week_share_review import ARMS,cases

MENU = tuple(f"{v}{t}x{n}" for v,t,n in product("SFM",range(2),(1,2,10)))
WEIGHTS = tuple(range(11))


def validate(v):
    first = v["early"]
    last = v["tail"]
    check(set(first)==set(MENU) and set(v["accepted"])==set(last))
    check(all(len(s)==2 and min(s)>=0 and max(s)<=37*10**6 for s in first.values()))
    check(all(0<=q<=37*10**6 for q in last.values()))
    chosen = [MENU[0]]
    seen = set(chosen)
    for origin,new in v["proposals"]:
        check(origin in chosen and new not in seen)
        step = 1 if first[origin][0]>=first[origin][1] else -1
        order = [MENU[(MENU.index(origin)+step*j)%len(MENU)] for j in range(1,len(MENU))]
        check(new==next(x for x in order if x not in seen))
        seen.add(new)
        if sum(first[new])<sum(first[origin]):
            chosen.append(new)
    check(seen==set(MENU) and chosen==v["accepted"])
    check(v["best"]==min(chosen,key=last.get) and v["calls"]==17*148+len(chosen)*37)


def evidence(label):
    all_groups = []
    for w in range(3):
        v = load(f"group_credit_{label}{w}.json")
        check(v["code"]==pin("group_credit.py") and v["label"]==label and v["wave"]==w)
        check(v["credit"]==pin("group_credit_kernel.json") and v["weekly"]==pin("weekly_kernel.json"))
        check(v["engine"]=="12b971039599625c156d2231f6d72a29c31a22e9c237689459b5f1a3c353f532")
        groups = v["groups"]
        check(len(groups)==10 and v["keys"]==11*sum(len(g["accepted"]) for g in groups))
        for i,g in enumerate(groups):
            validate(g)
            local = {k:sum(g["early"][k])+g["tail"][k] for k in g["accepted"]}
            peers = {k:sum(sum(h["early"][k]) for j,h in enumerate(groups) if j!=i) for k in local}
            check(len(g["picks"])==11)
            for k,actual in enumerate(g["picks"]):
                rank = {a:6*local[a]*(10-k)+k*peers[a] for a in local}
                ties = [a for a in MENU if a in rank and rank[a]==min(rank.values())]
                check(actual==(g["best"] if g["best"] in ties else ties[0]))
            all_groups.append(dict(g,local=local,peers=peers))
    return all_groups

def bounds(rows,groups,candidates,best):
    front = {(0,0):0}
    possible = 0
    floor = 0
    for i in range(0,30,10):
        limits = []
        blocks = []
        for row,g in zip(rows[i:i+10],groups[i:i+10],strict=True):
            allowed = set(g[candidates])
            loss = min(row[a][0] for a in allowed)
            possible += int(loss<row["E"][0])
            floor += loss
            limits.append(row["E"][0])
            blocks.append({tuple(row[a][:2]) for a in allowed})
        period = table(blocks,limits)
        front = advance(front,{k:x for k,x in period.items() if x<sum(limits)})
    hit_floor = max(total(rows,k,1) for k in ("G","E",best))
    cap = min(total(rows,k,0) for k in ("G",best))
    eligible = [w for (w,h),cost in front.items() if cost<cap and h>=hit_floor]
    return dict(max_wins=possible,floor=floor,constrained_max_wins=max(eligible,default=None),
                passes=any(w>=24 for w in eligible))


def fidelity(rows,groups):
    tally = Counter()
    for r,g in zip(rows,groups,strict=True):
        local = g["local"]
        peer = g["peers"]
        # Common denominator of 111 B, 666 peer and 185 C household-weeks.
        for a in local:
            y = 18*r[a][0]
            e = 30*local[a]-y
            f = 5*peer[a]-y
            tally.update(items=1,e2=e*e,f2=f*f,ef=e*f,mix_times4=(e+f)**2)
        for a,b in combinations(local,2):
            gap = r[a][0]-r[b][0]
            if not gap:
                continue
            tally["unequal_pairs"] += 1
            d = local[a]-local[b]
            h = peer[a]-peer[b]
            for name,z in (("three_local",d),("other_groups",h),("half",6*d+h),
                           ("gepa_tail",g["tail"][a]-g["tail"][b])):
                tally[name] += (gap*z==0)+2*(gap*z>0)
    check(tally["mix_times4"]==tally["e2"]+tally["f2"]+2*tally["ef"])
    tally["improved"] = tally["mix_times4"]<4*tally["e2"]
    return tally


def lineage(rows,groups):
    periods = [{k:[total(rows[w:w+10],k,i) for i in (0,1)] for k in WEIGHTS} for w in (0,10,20)]
    path = [5]
    checks = []
    for w in (0,1):
        old = path[-1]
        l,h = periods[w][old]
        choices = [(x,-y,k) for k,(x,y) in periods[w].items() if abs(k-old)==1 and x<l and y>=h]
        new = min(choices)[-1] if choices else old
        path.append(new)
        fresh = periods[w+1]
        loss,hits = [b-a for a,b in zip(fresh[old],fresh[new],strict=True)]
        changed = sum(g["picks"][old]!=g["picks"][new] for g in groups[10*(w+1):10*(w+2)])
        checks.append(dict(loss=loss,hits=hits,choices=changed,improved=loss<0 and hits>=0 and changed>0))
    value = [sum(periods[i][k][j] for i,k in enumerate(path)) for j in (0,1)]
    superior = all(value[0]<total(rows,k,0) and value[1]>=total(rows,k,1) for k in WEIGHTS)
    return dict(path=path,checks=checks,total=value,passed=superior and all(c["improved"] for c in checks))


def report(label):
    groups = evidence(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda a:(total(rows,a,0),-total(rows,a,1),a))
    for r,g in zip(rows,groups,strict=True):
        r["E"] = r[g["best"]]
        for k in WEIGHTS:
            r[k] = r[g["picks"][k]]
    ref = {name:[total(rows,name,i) for i in (0,1,2)] for name in ("E","G",best)}
    result = {}
    for k in WEIGHTS:
        x = summary(rows,k,"E")
        l,h = [total(rows,k,i) for i in (0,1)]
        changed = sum(g["picks"][k]!=g["best"] for g in groups)
        passed = x["passed"] and all(l<ref[a][0] and h>=ref[a][1] for a in ("G",best))
        result[k] = dict(total=[l,h],groups=x["groups"],period_loss=[-q[0] for q in x["periods"]],
                         switched=changed,passed=passed)
    return dict(reference=ref,primary=summary(rows,5,"E"),weights=result,passed=result[5]["passed"],
                lineage=lineage(rows,groups),error=fidelity(rows,groups),
                calls=sum(g["calls"] for g in groups),accepted=sum(len(g["accepted"]) for g in groups),
                accepted_limit=bounds(rows,groups,"accepted",best),weight_limit=bounds(rows,groups,"picks",best))


if __name__=="__main__":
    print(json.dumps({v:report(v) for v in ("retention","coverage")},sort_keys=True,indent=2))
