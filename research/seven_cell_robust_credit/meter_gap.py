"""Separate representation error from learner choice and attainable paths on C."""
from collections import Counter
import json
from pathlib import Path
import sys

from meter_review import HERE,check,loads,work


def step(base,previous):
    return [v+min(previous[j] for j in range(8) if (j^k).bit_count()<=1)
            for k,v in enumerate(base)]


def review(folder):
    inf = 10**12
    dp = [0]+[inf]*7
    rows = []
    classes = Counter()
    component = Counter()
    for g in range(1,10):
        b = json.loads((HERE/f"meter_b{g}.json").read_bytes())
        c = json.loads((HERE/f"meter_c{g}.json").read_bytes())
        current = loads(folder,g,"C")
        results,stats = work(current,b["models"])
        check(stats==c["budget"],"deployment")
        pool = [q["cost"] for q in c["learners"]]
        dp = step(pool,dp)
        owner = c["source"]
        best_rule = min(pool)
        realized = oracle_pool = proposal = hindsight = 0
        for i,tracks in results.items():
            picks = b["meter"][str(i)]["pick"]
            costs = [sum(t[0]) for t in tracks]
            sequences = {tracks[k][3] for k in picks}
            classes[str(len(sequences))] += 1
            p = b["models"][str(i)]["p"]
            low = 0
            items = current[i]
            for j in range(0,len(items),28):
                errors = [abs(y-x) for _,x,y in items[j:j+28]]
                low += (sum(min(p,t) for t in errors)*10**6)//(28*p+sum(errors))
            all_best = min(costs)
            options = min(costs[t] for t in picks)
            actual = costs[picks[owner]]
            check(low<=all_best<=options<=actual,"nested options")
            for t in range(12):
                if costs[t]==all_best:
                    component[str(t)] += 1
            realized += actual
            oracle_pool += all_best
            proposal += options
            hindsight += low
        check(realized==pool[owner] and proposal<=best_rule,"realized path")
        rows.append(dict(g=g,actual=realized,free_rule=best_rule,per_meter=proposal,
                         all_arms=oracle_pool,oracle=hindsight))
    path = json.loads((HERE/"meter_paths.json").read_bytes())
    levels = {k:sum(r[k] for r in rows) for k in rows[0] if k!="g"}
    levels["path"] = min(dp)
    check(levels["actual"]==path["cost"] and
          levels["path"]==path["witness"]["all"]["cost"],"independent path recursion")
    order = ["actual","path","free_rule","per_meter","all_arms","oracle"]
    reductions = {k:levels[left]-levels[k] for left,k in zip(order,order[1:])}
    check(min(reductions.values())>=0 and sum(reductions.values())==
          levels["actual"]-levels["oracle"],"accounting")
    return dict(costs=levels,lowering_to=reductions,unique_sequences=dict(classes),
                best_arm_including_ties=dict(component),cohorts=rows)


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),sort_keys=True,indent=2))
