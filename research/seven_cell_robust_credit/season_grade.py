"""Settle only after the action digest exists. Check native decisions by direct coefficients."""
from collections import Counter
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from season_feed import reconstruct,FIELDS
from season_market import (ALL,Kernel,Switch,check,contrasts,develop,digest,grade,wire,OPTIONS)
from season_run import file


def again(values,api,model):
    base,steps = contrasts(values,api)
    if len(steps)<10:
        return None
    cols = [set(base) for _ in ALL]
    for i,j,s,g in steps:
        v = [0,75631,60792,112281,99404,112281 if s[0]<0 else 99404,
             112281 if s[0]<=0 else 99404,94203]
        moves = [False]+[sum(a*b for a,b in zip(s,OPTIONS[k],strict=True))>g for k in v[1:]]
        moves.append(round(1e6*float(model.predict([[*s,min(g,3048)]])[0]))>0)
        for chosen,m in zip(cols,moves,strict=True):
            if m:
                chosen.remove(j)
                chosen.add(i)
    return [sorted(c) for c in cols]


def bill(visible,truth,decisions):
    quota = {k:n//4 for k,n in Counter(s[:10] for s,x in visible).items() if n>=4}
    check(len(visible)==len(truth) and len(decisions)==len(ALL))
    result = []
    for indices in decisions:
        check(sorted(set(indices))==indices and all(0<=t<len(visible) for t in indices))
        check(dict(Counter(visible[t][0][:10] for t in indices))==quota)
        y = grade(set(indices),truth)
        hit = sum(t>20 for t in truth)
        fallback = sum(truth)
        expected = [len(truth)-hit+sum(1 if truth[t]>20 else -1 for t in indices),
                    fallback+sum(20-truth[t] for t in indices),len(indices)]
        check(list(y)==expected)
        result.append(expected)
    return result


def settle(root,hour,native,index,work):
    home = work/str(index)
    plan = file(f"season_plan_{index}")
    source = file(f"season_panel_{index}")
    call = file(f"season_actions_{index}")
    check(source["index"]==plan["index"]==call["index"]==index)
    check(call["plan"]==source["plan"]==digest((home/"plan").read_bytes()))
    check(plan==json.loads((home/"plan").read_bytes()) and list(ALL)==call["models"])
    def load(key,hash_value):
        b = (home/key).read_bytes()
        check(digest(b)==hash_value)
        return json.loads(b)
    visible = load("visible",call["visible"])
    actions = load("choices",call["actions"])
    check(source["visible"]==call["visible"] and sorted(actions)==call["keys"])
    check(set(visible)==set(FIELDS)==set(source["sources"]))
    f = Switch(native)
    api = Kernel(hour)
    try:
        _,model,mark = develop(root,api,f)
        check(file("season_initial")["development"]==mark)
        for k,v in visible.items():
            check(actions.get(k)==(again(v,api,model) if v else None))
    finally:
        api.close()
        f.close()
    truth = load("answers",source["answers"])
    check(set(truth)==set(visible))
    table = {}
    words = {}
    for k in sorted(visible):
        stats,series = reconstruct((home/(k+".csv")).read_bytes(),k,index)
        check(stats==source["sources"][k])
        check(visible[k]==[[s,x] for s,x,y in series] and truth[k]==[abs(x-y) for s,x,y in series])
        if k in actions:
            table[k] = bill(visible[k],truth[k],actions[k])
            words[k] = [digest(wire(v)) for v in actions[k]]
    check(len(table)>=5 and set(table)==set(actions))
    return dict(**plan,table=table,action_hash=words,inputs=digest(wire(source)),
                samples=sum(len(visible[k]) for k in actions),reads=sum(r[0][2] for r in table.values()),
                action_receipt=digest(wire(call)))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(settle(*map(Path,sys.argv[1:4]),int(sys.argv[4]),Path(sys.argv[5])),
                         indent=2,sort_keys=True))
