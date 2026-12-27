"""Check every integer decision from the two B panels before using the disclosed C outcomes."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json

from group_complete_review import expanded
from group_credit_review import MENU,bounds
from price_memory_review import FIXED,check,load,pin,summary,total
from week_share_review import ARMS,cases

FROZEN = "01ef475260bd8d8886477e5064897c2afc654c5811061746495eeebeaed90ef9"
LABELS = ("retention","coverage")
RULES = range(4)
K = range(5)


def structure(g,peers):
    first,last = [],[]
    for k in MENU:
        x,y = g["early"][k]
        z = g["tail"][k]
        p = sum(u["early"][k][0]+u["early"][k][1] for u in peers)
        q = sum(u["early"][k][1]+u["tail"][k] for u in peers)
        first.append((18*(x+y),36*y,2*p,36*y+18*(y-x)))
        last.append((18*(y+z),36*z,2*q,36*z+18*(z-y)))
    return [list(zip(*scores,strict=True)) for scores in (first,last)]


def recompute(label):
    check(pin("contrast_gate.json")==FROZEN)
    evidence = load("contrast_gate.json")
    check(evidence["code"]==pin("contrast_gate.py") and
          evidence["kernel"]==pin("contrast_gate_kernel.json") and evidence["checks"][0]==2592)
    groups,_ = expanded(label)
    check(len(evidence["panels"])==6)
    for w in range(3):
        panel = evidence["panels"][3*LABELS.index(label)+w]
        check(panel["wave"]==w and panel["label"]==label and panel["keys"]==1440 and panel["pairs"]==6120)
        check(panel["sources"]==[pin(f"group_{j}_{label}{w}.json") for j in ("credit","complete")])
        batch = groups[10*w:10*w+10]
        trace = sha256()
        for g,d in zip(batch,panel["groups"],strict=True):
            early,future = structure(g,[u for u in batch if u is not g])
            metrics,picks = [],[]
            for t in RULES:
                scores = early[t]
                for x in (*scores,*future[t]):
                    trace.update((x+666000000).to_bytes(8,"little"))
                e = [u-36*g["tail"][k] for u,k in zip(scores,MENU,strict=True)]
                for a,b in combinations(e,2):
                    trace.update(((a-b)**2).to_bytes(8,"little"))
                raw = sum(x*x for x in e)
                metrics.append([18*raw-sum(e)**2,raw,sum(map(abs,e))])
                v = future[t]
                idx = MENU.index(g["best"])
                chosen = idx if v[idx]==min(v) else v.index(min(v))
                picks.append(MENU[chosen])
            check(metrics==d["metrics"] and picks==d["picks"])
            g.update(future=future,gate=d)
        check(trace.hexdigest()==panel["trace"])
        pooled = [sum(g["gate"]["metrics"][t][0] for g in batch) for t in RULES]
        for g in batch:
            d = g["gate"]
            metrics = d["metrics"]
            check(d["shared"]==pooled.index(min(pooled)))
            for name,column in [("raw",1),("absolute",2)]:
                check(d[name]==min(RULES,key=lambda t:metrics[t][column]))
            for k in K:
                values = [(36-10*k)*metrics[t][0]+k*pooled[t] for t in RULES]
                check(d["routes"][k]==values.index(min(values)))
            g["frozen"] = d["picks"]
    return groups

def temporal(groups,rows):
    score = Counter()
    for g,r in zip(groups,rows,strict=True):
        d = g["gate"]
        truth = [r[k][0] for k in MENU]
        error = []
        for t in RULES:
            e = [5*v-36*x for v,x in zip(g["future"][t],truth,strict=True)]
            risk = 18*sum(v*v for v in e)-sum(e)**2
            error.append(risk)
            regret = r[d["picks"][t]][0]-min(truth)
            check(regret>=0 and 9*(36*regret)**2<=risk)
            score[f"regret_{t}"] += regret
            score["verified_bounds"] += 1
        prior = [m[0] for m in d["metrics"]]
        for a,b in combinations(RULES,2):
            v = (prior[a]-prior[b])*(error[a]-error[b])
            score["pair_same" if v>0 else "pair_reverse" if v<0 else "pair_tie"] += 1
        chosen = d["routes"][0]
        score["same_min_risk"] += int(error[chosen]==min(error))
        score["regret"] += r[d["picks"][chosen]][0]-min(truth)
        score["same_min_loss"] += int(r[d["picks"][chosen]][0]==min(r[k][0] for k in d["picks"]))
    return score


def inherit(groups,rows):
    def outcome(start,route):
        selected = rows[start:start+10]
        return total(selected,route,0),total(selected,route,1)
    path = [0]
    rounds = []
    for i in (0,10):
        p = path[-1]
        b,c = outcome(i,p)
        feasible = [(x,-y,k) for k in K for x,y in [outcome(i,k)] if abs(k-p)==1 and x<b and y>=c]
        q = min(feasible)[2] if feasible else p
        path.append(q)
        loss,hits = [a-b for a,b in zip(outcome(i+10,q),outcome(i+10,p),strict=True)]
        changes = sum(t["gate"]["picks"][t["gate"]["routes"][p]]!=
                      t["gate"]["picks"][t["gate"]["routes"][q]] for t in groups[i+10:i+20])
        rounds.append(dict(loss=loss,hits=hits,changed=changes,passed=loss<0 and hits>=0 and changes>0))
    l,h = [sum(outcome(10*i,q)[j] for i,q in enumerate(path)) for j in (0,1)]
    best = all(l<total(rows,k,0) and h>=total(rows,k,1) for k in K)
    return dict(path=path,total=[l,h],checks=rounds,passed=best and all(a["passed"] for a in rounds))


def compare(label):
    groups = recompute(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    fixed = [f"fixed{j}" for j in RULES]
    controls = ["raw","absolute","shared"]
    shifts = [f"shift{j}" for j in range(1,10)]
    for i,(g,r) in enumerate(zip(groups,rows,strict=True)):
        d = g["gate"]
        for a,b in [("E","best"),("F","F"),("V","V")]:
            r[a] = r[g[b]]
        for k in K:
            r[k] = r[d["picks"][d["routes"][k]]]
        for t in RULES:
            r[fixed[t]] = r[d["picks"][t]]
        for key in controls:
            r[key] = r[d["picks"][d[key]]]
        for shift,key in enumerate(shifts,1):
            other = groups[10*(i//10)+(i+shift)%10]["gate"]["routes"][0]
            r[key] = r[d["picks"][other]]
    refs = ("G","E","F","V",best)
    cheap = min(refs,key=lambda k:total(rows,k,0))
    high = max(refs,key=lambda k:total(rows,k,1))
    for r in rows:
        r["hard"] = (r[cheap][0],r[high][1])
    def view(key):
        s = summary(rows,key,"E")
        value = [total(rows,key,j) for j in (0,1)]
        return dict(total=value,delta=[-s["gain"][0],s["gain"][1]],groups=s["groups"],
                    periods=[-p[0] for p in s["periods"]],passed=s["passed"] and value[0]<total(rows,cheap,0)
                    and value[1]>=total(rows,high,1))
    def dominates(k):
        return total(rows,0,0)<total(rows,k,0) and total(rows,0,1)>=total(rows,k,1)
    rotated = [sum(total(rows,key,j) for key in shifts) for j in (0,1)]
    rotation = total(rows,0,0)*9<rotated[0] and total(rows,0,1)*9>=rotated[1]
    main = view(0)
    choices = Counter(t["gate"]["routes"][0] for t in groups)
    test = main["passed"] and rotation and all(dominates(k) for k in controls)
    return dict(main=main,counts=choices,passed=test,controls={k:view(k) for k in (*controls,*fixed,*refs)},
                sharing=[view(k) for k in K],rotations=[view(k) for k in shifts],sum_rotations=rotated,
                dominates_rotation=rotation,temporal=temporal(groups,rows),inherit=inherit(groups,rows),
                capacity=bounds(rows,groups,"frozen","hard"))


if __name__=="__main__":
    print(json.dumps({label:compare(label) for label in LABELS},sort_keys=True,indent=2))
