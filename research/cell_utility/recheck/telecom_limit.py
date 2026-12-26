"""Independent raw telecom task census. No calls or target text are published."""
from collections import Counter,defaultdict
from itertools import combinations,product
from pathlib import Path
import json
import subprocess
import sys

from .milestone19 import need

REV = "9daa383b5fe51615248e320759c86a9e100ba5fa"
PRICE = 3332


def subjects(repo):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*args])
    def raw(name,oid):
        ref = REV+":data/tau2/domains/telecom/"+name+".json"
        need(git("rev-parse",ref).decode().strip()==oid)
        return json.loads(git("cat-file","blob",oid))
    splits = raw("split_tasks","a5b01687eaaa5c669f792bff33c0d6ec13be36fd")
    tasks = raw("tasks","6f41a5e3489e187fa247d729706509d8250a31c1")
    ordered = {str(v["id"]):v for v in tasks}
    need(len(ordered)==len(tasks))
    ids = {}
    for k in ("train","test"):
        ids[k] = set(map(str,splits[k]))
        need(len(ids[k])==len(splits[k]))
    need(ids["train"].isdisjoint(ids["test"]) and ids["test"]|ids["train"]==set(map(str,splits["base"])))
    out = {}
    for k,keys in ids.items():
        table = defaultdict(Counter)
        for i in sorted(keys):
            row = ordered[i]
            x = row["user_scenario"]["instructions"]["reason_for_call"]
            actions = row["evaluation_criteria"]["actions"]
            need(isinstance(x,str) and isinstance(actions,list))
            y = frozenset(t["name"] for t in actions if t.get("requestor","assistant")=="assistant")
            table[x][y] += 1
        out[k] = table
    return out


def points(y,z):
    n = len(y)+len(z)
    return int(y==z),20000*len(y&z)//n if n else 10000


def subsets(names):
    for n in range(len(names)+1):
        for z in combinations(sorted(names),n):
            yield frozenset(z)


def utility(pt):
    return pt[0]*PRICE+pt[1],pt[0],pt[1]


def evaluate(group,menu):
    """An oracle may choose the entry after learning the correct set."""
    total = [0,0]
    for y,count in group.items():
        score = max((points(y,z) for z in menu),key=utility)
        for i,s in enumerate(score):
            total[i] += count*s
    return tuple(total)


def compress(pairs):
    out = {}
    for h,v in pairs:
        out[h] = max(out.get(h,-1),v)
    return {h:v for h,v in out.items() if all(t<=h or r<v for t,r in out.items())}


def group_scores(group,k):
    choices = list(subsets(frozenset().union(*group)))
    size = min(k,len(choices))
    return compress(evaluate(group,menu) for menu in combinations(choices,size))


def curve(groups,k):
    table = {0:0}
    for row in groups:
        pairs = group_scores(row,k)
        table = compress((x+y,a+b) for (x,a),(y,b) in product(table.items(),pairs.items()))
    h,f = max(table.items(),key=utility)
    return dict(best_hits=h,best_sum=f,objective=utility((h,f))[0],max_hits=max(table),
                sum_at_max_hits=table[max(table)],max_sum=max(table.values()))


def run(repo):
    data = subjects(repo)
    groups = sorted(data["test"].values(),key=lambda r:sum(r.values()))
    need(len(groups)==3 and sum(map(len,data["test"].values()))==10)
    observed = []
    independent = []
    for row in groups:
        options = list(subsets(frozenset().union(*row)))
        pairs = [evaluate(row,[z]) for z in options]
        observed.append([sum(row.values()),len(options),max(map(utility,pairs))[0]])
        independent.append(pairs)
    all_pairs = [(sum(h for h,f in p),sum(f for h,f in p)) for p in product(*independent)]
    ref = json.loads((Path(__file__).parent/"changes1013.json").read_bytes())["telecom"]
    need(observed==ref["groups"] and PRICE==ref["price"])
    need(max(map(utility,all_pairs))[0]==ref["conditional_total"])
    need(max(f for h,f in all_pairs if h>=ref["minimum_hits"])==243330)
    # All integer prices supporting the published optimum, including ties.
    lo = max((f-243330+20-h)//(21-h) for h,f in all_pairs if h<21)
    hi = min((243330-f)//(h-21) for h,f in all_pairs if h>21)
    need(lo<=PRICE<=hi)
    oracle = {str(k):curve(groups,k) for k in range(1,5)}
    for k,v in oracle.items():
        need(v["max_hits"]==sum(sum(sorted(x.values(),reverse=True)[:int(k)]) for x in groups))
    return dict(revision=REV,price=PRICE,matched_groups=observed,choices=len(all_pairs),
                deterministic_frontier=compress(all_pairs),supporting_integer_prices=[lo,hi],
                additional_symbols=oracle,perfect_label_known_to_encoder=True,deployable=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
