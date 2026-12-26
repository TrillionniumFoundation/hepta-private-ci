"""Task-weighted metrics within each stream, equal weights across streams."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean,median
import sys

from .lock import HERE
from .run import EDIT,VARIANTS


def summary(panels,subset):
    result = {}
    for arm in VARIANTS:
        scores = [p[subset]["scores"] for p in panels]
        loss = [v[arm]["brier"] for v in scores]
        delta = [v["personal"]["brier"]-v[arm]["brier"] for v in scores]
        result[arm] = dict(brier=mean(loss),hit=mean(v[arm]["hit"] for v in scores),
                           wins=sum(x<0 for x in delta),ties=sum(x==0 for x in delta),
                           losses=sum(x>0 for x in delta),low=min(delta),high=max(delta))
    return result


def costs(panels):
    values = [v for p in panels for v in p["waves"]]
    traffic = Counter()
    for wave in values:
        traffic.update(wave["traffic"])
    audit = {k:max(v["audit"][k] for v in values) for k in values[0]["audit"]}
    return dict(traffic=traffic,audit=audit,no_prior=sum(v["no_prior_step"] for v in values),
                largest=max(v["largest_local_prefix"] for v in values),changed=sum(v["changed"] for v in values),
                shadow_accept=sum(v["shadow_accept"] for v in values),
                rows=sum(v["rows"] for v in values),tasks=sum(v["tasks"] for v in values))


def times(clock):
    panels = clock["panels"].values()
    waves = [w for p in panels for w in p["waves"]]
    aggregate = {name:sum(w[name] for w in waves)/1.e9 for name in
                 ("predict_audit","append","pooled","others","shadows","edits_audit")}
    case = {}
    for arm in EDIT:
        def total(p,name):
            return sum(w["edit_clocks"][arm][name] for w in p["waves"])
        def average(name):
            return median(total(p,name) for p in panels)/1.e6
        case[arm] = dict(dual=average("dual"),primal=average("primal"),
                         wins=sum(total(p,"dual")<total(p,"primal") for p in panels),
                         last=sum(p["waves"][-1]["edit_clocks"][arm]["dual"] for p in panels)/1.e6)
    return dict(total=clock["total"]/1.e9,binding=clock["binding"]/1.e9,projection=clock["projection"]/1.e9,
                reference=sum(p["reference"] for p in panels)/1.e9,edits=case,**aggregate)


if __name__=="__main__":
    records = json.loads((HERE/"results.json").read_text())["panels"]
    panels = records.values()
    print(costs(panels))
    for subset in ("all","later"):
        print(subset)
        for k,r in summary(panels,subset).items():
            print(k,*[round(v,6) for v in r.values()])
    for domain in ("airline","retail"):
        for order in ("","forward","reverse"):
            group = [v for k,v in records.items() if k.startswith(domain) and k.endswith(order)]
            metrics = summary(group,"later")
            print(domain,order,*[round(metrics[k]["brier"],6) for k in VARIANTS])
    for key,panel in records.items():
        print(key,*[round(panel["later"]["scores"][k]["brier"],6) for k in VARIANTS])
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(times(json.loads((HERE/path).read_text())))
