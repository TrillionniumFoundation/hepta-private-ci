"""Rank B requests using the frozen forest and disclosed scalar receipts. No alternative results."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import json
import sys

from set_value_fit import inputs,posterior
from set_value_predict import fitted
from sharp import score
from sharp_audit import events,read
from sense_prepare import HERE,check,digest,dump,pin,put


def build(folder,source,plans,out):
    model = fitted(folder/"model")
    observations,_ = inputs(folder/"B","B")
    names,rows = events(source,"B")
    j = names.index("majority")
    actions = folder/"B.out"
    check(digest(actions)==read("set_value_forecast_B.json")["output"],"existing forecast")
    expect = json.loads(actions.read_bytes())
    forecasts = {}
    stats = Counter()
    for i,(obs,rec,log) in enumerate(zip(observations["inputs"],expect,rows,strict=True)):
        w,n,choices,r = log
        a,b = choices[0],choices[j]
        law = posterior(model,obs[0])["law"]
        check(pin(dump(law))==rec["posterior"] and choices==[rec["choices"][k] for k in names],"prior")
        compatible = {y:q for y,q in law.items() if score(a,y)==r}
        if not compatible:
            stats["unsupported"] += 1
            compatible = law
        den = sum(compatible.values())
        hit = Fraction(compatible.get(b,0),den)
        cost = Fraction(sum(q*score(b,y) for y,q in compatible.items()),den)
        forecasts[i] = (rec["expected"][j],rec["expected"][j]-rec["expected"][0],hit,cost,w)
    orders = {}
    store = {}
    for tag in ("B.open","B.closed"):
        note = read("sharp_plan.json")["results"][tag]
        check(note["control"]=="majority" and digest(plans/tag)==note["orders"],"selector")
        queues = json.loads((plans/tag).read_bytes())
        def key(i):
            first,gap,hit,cost,w = forecasts[i]
            return hit,cost,-w,i
        u = queues["input"]
        options = dict(prior=sorted(u,key=lambda i:(forecasts[i][0],i)),
                       margin=sorted(u,key=lambda i:(forecasts[i][1],i)),
                       conditional=sorted(u,key=key),**queues)
        check(all(sorted(x)==u for x in options.values()),"orders")
        store[tag] = options
        orders[tag] = dict(n=len(u),digests={k:pin(dump(x)) for k,x in options.items()},
                           hit_rates=len(set(forecasts[i][2] for i in u)),
                           expected_costs=len(set(forecasts[i][3] for i in u)))
    put(out,dump(store))
    return dict(inputs={k:digest(HERE/k) for k in ("sharp_order.py","sharp_plan.json","sharp_observe.json",
                  "set_value_forecast_B.json","set_value_fit.json")},stats=stats,orders=orders,output=digest(out))


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
