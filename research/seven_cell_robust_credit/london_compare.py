"""Reconstruct the four choices independently and audit the predeclared gates."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPTIONS = ("D","R",*(f"M{i}" for i in range(6)))
ALL = (*OPTIONS,"parent","oracle")


def require(ok,name):
    if not ok:
        raise ValueError(name)


def read(name):
    raw = (HERE/name).read_bytes()
    return json.loads(raw),sha256(raw).hexdigest()


def criterion(prefix,model,base,arm):
    loss = 0
    for result in prefix:
        differences = []
        for group in result["groups"]:
            values = group[arm]["loss"]-group["D"]["loss"]
            differences.append(values//185)
        loss += (16-model)*sum(differences)+10*model*max(differences)
        if base!=arm:
            loss += 16000
    return loss


def step(prefix,model,base):
    return min(OPTIONS,key=lambda arm:(criterion(prefix,model,base,arm),arm!=base))


def aggregate(data,choices):
    total = Counter()
    for r,k in zip(data,choices,strict=True):
        for field in ("loss","hits","reads"):
            total[field] += r["total"][k][field]
    return {**total,"choices":choices}


def recompute(data,plans):
    model = 0
    active = "M0"
    differences = []
    itineraries = {"live":[],"follow":[],"fixed":[]}
    altered = 0
    for w,proposal in enumerate(plans):
        baseline = data[:w]
        scores = {}
        for child in range(17):
            if child in {model,max(0,model-4),min(16,model+4)}:
                scores[child] = 0
                for t in range(w):
                    for anchor in ["D","M0"]:
                        method = step(data[:t],child,anchor)
                        scores[child] += data[t]["total"][method]["loss"]
        u = min(scores,key=lambda x:(scores[x],x!=model,x))
        votes = {anchor:[step(baseline,x,anchor) for x in (model,u)]
                 for anchor in {"D","M0",active}}
        varied = any(a!=b for a,b in votes.values())
        altered += int(varied)
        previous = itineraries["fixed"][-1] if w else "M0"
        fixed = step(baseline,0,previous)
        follow = min(OPTIONS,key=lambda a:sum(r["total"][a]["loss"] for r in baseline)) if w else "M0"
        chosen = votes[active][-1]
        check = dict(after=u,before=model,wave=w,empirical={str(k):v for k,v in scores.items()},
                     origin=active,fixed=fixed,follow=follow,live=chosen,votes=votes,varied=varied)
        require(proposal==check,"plan")
        row = data[w]["total"]
        delta = {a:row[y]["loss"]-row[x]["loss"] for a,(x,y) in votes.items()}
        differences.append(dict(D=delta["D"],M0=delta["M0"],interaction=delta["M0"]-delta["D"],
                                inherited=delta[active],varied=varied))
        for name,route in itineraries.items():
            route.append(check[name])
        active,model = chosen,u
    return {name:aggregate(data,choices) for name,choices in itineraries.items()},differences,altered


def comparisons(data,planned):
    traces,delta,switches = recompute(data,planned)
    merged = {a:aggregate(data,[a]*4) for a in ALL}
    for t in data:
        require(len(t["groups"])==10 and len(t["weeks"])==5,"dimensions")
        for col in ("groups","weeks"):
            for part in t[col]:
                require(len({part[a]["reads"] for a in ALL})==1,"billing")
            for a in ALL:
                for k in ("reads","loss","hits"):
                    require(sum(part[a][k] for part in t[col])==t["total"][a][k],"sum")
    def lower(a,b,grouped):
        blocks = [r for t in data for r in t["groups"]] if grouped else [t["total"] for t in data]
        return sum(v[a]["loss"]<v[b]["loss"] for v in blocks)
    def stronger(treatment,others):
        top = min((x["loss"],-x["hits"]) for x in others)
        return treatment["loss"]<top[0] and treatment["hits"]>=-top[1]
    m,p = merged["M0"],merged["parent"]
    common = (stronger(m,[p]) and lower("M0","parent",True)>=32 and lower("M0","parent",False)>=3)
    other = [merged[a] for a in OPTIONS if a!="M0"]
    strong = common and stronger(m,other) and lower("M0","D",True)>=32
    contrasts = [merged[a] for a in OPTIONS]+[traces[k] for k in ("fixed","follow")]
    totals = {start:sum(d[start] for d in delta) for start in ("M0","D","interaction","inherited")}
    improved = (switches>=2 and totals["D"]<0 and totals["M0"]<0 and
                stronger(traces["live"],contrasts))
    wins = {k:dict(group=lower("M0",k,True),wave=lower("M0",k,False)) for k in ALL}
    return dict(fixed=merged,wins=wins,paths=traces,exchanges=delta,net=totals,
                gate=dict(parent=common,all=strong,changes=switches,modifier=improved))


def posthoc(data):
    # Precompute 17 integer preference values, four horizons and all parent states.
    table = [{(m,p):step(data[:t],m,p) for m in range(17) for p in OPTIONS}
             for t in range(4)]
    def simulate(vector):
        parent = "M0"
        choices = []
        for i,m in enumerate(vector):
            parent = table[i][m,parent]
            choices.append(parent)
        return tuple(choices)
    fixed = [aggregate(data,simulate([u]*4)) for u in range(17)]
    possible = {simulate((0,*v)) for v in product(range(17),repeat=3)}
    admissible = {simulate((0,0,u,v)) for u in (0,4)
                  for v in {u,max(0,u-4),min(16,u+4)}}
    def best(paths):
        totals = [aggregate(data,seq) for seq in sorted(paths)]
        return dict(number=len(paths),best=min(totals,key=lambda r:(r["loss"],-r["hits"])))
    return dict(fixed_models=fixed,neighbors=best(admissible),free_model=best(possible),
                any_method=best(list(product(OPTIONS,repeat=4))))


def assemble():
    prior = []
    data = []
    selections = []
    ranks = 0
    for w in range(4):
        model,freeze = read(f"london_fit{w}.json")
        result,stamp = read(f"london_results{w}.json")
        service,_ = read(f"london_calls{w}.json")
        require(model["sequence"]==prior,"training order")
        require(freeze==service["frozen"]==result["training"],"state identity")
        require(service["wave"]==result["wave"]==model["selection"]["wave"]==w,"wave")
        calls = service["one_run"]
        require(calls["digest"]==result["traces"] and service["new_process_equal"],"service")
        require(calls["rank_calls"]==result["scores"]==414400,"scores")
        require(all(calls["billing"][k]==result["total"][k]["reads"]
                    for k in (*OPTIONS,"parent")),"reads")
        ranks += model["calls"]
        prior.append([freeze,stamp])
        data.append(result)
        selections.append(model["selection"])
    return dict(ledger=prior,modifiers=selections,ranks=ranks,posthoc=posthoc(data),
                **comparisons(data,selections))


if __name__=="__main__":
    print(json.dumps(assemble(),indent=2,sort_keys=True))
